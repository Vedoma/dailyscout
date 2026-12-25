# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Claude (Anthropic) LLM adapter.

Uses the Anthropic Python SDK with native tool calling for structured
scoring and summarization output.
"""

import logging
import time
from typing import Any

from anthropic import Anthropic

from ..helpers import _call_with_retry
from ..models import Impact, NewsArticle, Stake
from ..stakes import resolve_stakes
from . import _answer, _extract, _impact, _plan
from ._mark import with_marks, with_stakes
from ._shared import (
    apply_scores_to_batch,
    apply_summaries,
    build_filter_system,
    build_summarize_system,
    ensure_fallback_summaries,
    format_articles_for_filtering,
    format_articles_for_summarizing,
)
from .base import ArticleMentions, KBAnswer, LLMAdapter, QuestionPlan

logger = logging.getLogger(__name__)

_FILTER_TOOL: dict[str, Any] = {
    "name": "score_articles",
    "description": "Return relevance scores and categories for each article.",
    "input_schema": {
        "type": "object",
        "properties": {
            "results": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "article_number": {"type": "integer"},
                        "score": {"type": "integer", "minimum": 0, "maximum": 10},
                        "category": {
                            "type": "string",
                            "enum": ["Tech", "Business", "Skip"],
                        },
                        "reasoning": {"type": "string"},
                    },
                    "required": ["article_number", "score", "category", "reasoning"],
                },
            }
        },
        "required": ["results"],
    },
}

_SUMMARIZE_TOOL: dict[str, Any] = {
    "name": "summarize_articles",
    "description": "Return 2-3 sentence summaries for each article.",
    "input_schema": {
        "type": "object",
        "properties": {
            "summaries": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "article_number": {"type": "integer"},
                        "summary": {"type": "string"},
                    },
                    "required": ["article_number", "summary"],
                },
            }
        },
        "required": ["summaries"],
    },
}


class ClaudeAdapter(LLMAdapter):
    """LLM adapter backed by Anthropic Claude.

    Uses ``tool_choice`` to force structured JSON output via Claude's native
    tool-calling mechanism.  Supports per-task model routing through
    ``config["model_filter"]`` and ``config["model_summarize"]``.
    """

    @classmethod
    def from_env(cls) -> "ClaudeAdapter":
        """Build from ``ANTHROPIC_API_KEY``."""
        from ..plugins import require_env

        return cls(api_key=require_env("ANTHROPIC_API_KEY", "Claude"))

    def __init__(self, api_key: str) -> None:
        """Initialize with an Anthropic API key.

        Args:
            api_key: Anthropic API key (typically from ``ANTHROPIC_API_KEY``).
        """
        self._client = Anthropic(api_key=api_key)

    def filter_and_categorize(
        self,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> list[NewsArticle]:
        """Score and categorize articles in batches using Claude tool calling.

        Args:
            articles: Raw articles fetched from source adapters.
            config: Pipeline configuration dictionary.

        Returns:
            Top-N articles sorted by descending relevance score.

        Raises:
            No exceptions raised; failures are logged and batches skipped.
        """
        logger.info("Filtering articles with Claude…")

        batch_size: int = config.get("batch_size", 5)
        model: str = config.get(
            "model_filter", config.get("model", "claude-haiku-4-5-20251001")
        )
        min_score: int = config.get("min_relevance_score", 5)
        max_attempts: int = config.get("retry_max_attempts", 3)
        top_n: int = config.get("top_n_stories", 10)
        sleep_s: float = config.get("batch_sleep_seconds", 1.0)

        stakes, _ = resolve_stakes(config)
        system = with_stakes(build_filter_system(config), stakes)
        tool = {
            **_FILTER_TOOL,
            "input_schema": with_marks(_FILTER_TOOL["input_schema"], stakes),
        }
        filtered: list[NewsArticle] = []

        for i in range(0, len(articles), batch_size):
            batch = articles[i : i + batch_size]
            prompt = (
                "Analyze these tech/business articles and call the score_articles tool "
                "with relevance scores and categories.\n\n"
                f"{format_articles_for_filtering(batch)}"
            )

            try:

                def _make_call(p=prompt, m=model):
                    # Anthropic SDK overloads require typed-dict tool/message
                    # params; our plain-dict schemas match at runtime but are
                    # not statically inferable as ToolParam/MessageParam.
                    return self._client.messages.create(  # type: ignore[call-overload]
                        model=m,
                        max_tokens=2000,
                        system=system,
                        tools=[tool],
                        tool_choice={"type": "tool", "name": "score_articles"},
                        messages=[{"role": "user", "content": p}],
                    )

                response = _call_with_retry(_make_call, max_attempts=max_attempts)
                self._record_response_usage(model, response)

                tool_input = None
                for block in response.content:
                    if block.type == "tool_use" and block.name == "score_articles":
                        tool_input = block.input
                        break

                if not tool_input:
                    logger.error(
                        "No tool_use block in response for batch at index %d — skipping",
                        i,
                    )
                    continue

                filtered.extend(
                    apply_scores_to_batch(
                        batch, tool_input.get("results", []), min_score, stakes
                    )
                )
                time.sleep(sleep_s)

            except Exception as e:
                logger.error(
                    "LLM filtering failed for batch at index %d: %s — skipping batch",
                    i,
                    e,
                )

        filtered.sort(key=lambda x: x.relevance_score, reverse=True)
        logger.info("Filtered to %d relevant articles", len(filtered))
        return filtered[:top_n]

    def generate_summaries(
        self,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> list[NewsArticle]:
        """Generate 2-3 sentence summaries for all articles in one batched call.

        Args:
            articles: Pre-filtered articles to summarize.
            config: Pipeline configuration dictionary.

        Returns:
            The same list with ``summary`` populated on each article.

        Raises:
            No exceptions raised; failures are logged and descriptions used
            as fallback.
        """
        logger.info("Generating summaries with Claude…")

        model: str = config.get(
            "model_summarize", config.get("model", "claude-sonnet-4-20250514")
        )
        max_attempts: int = config.get("retry_max_attempts", 3)

        prompt = (
            "Summarize each article in 2-3 clear, informative sentences. "
            "Call the summarize_articles tool with all summaries.\n\n"
            f"{format_articles_for_summarizing(articles)}"
        )

        try:

            def _make_call(p=prompt, m=model):
                # Anthropic SDK overloads require typed-dict tool/message
                # params; our plain-dict schemas match at runtime but are
                # not statically inferable as ToolParam/MessageParam.
                return self._client.messages.create(  # type: ignore[call-overload]
                    model=m,
                    max_tokens=3000,
                    system=build_summarize_system(config),
                    tools=[_SUMMARIZE_TOOL],
                    tool_choice={"type": "tool", "name": "summarize_articles"},
                    messages=[{"role": "user", "content": p}],
                )

            response = _call_with_retry(_make_call, max_attempts=max_attempts)
            self._record_response_usage(model, response)

            tool_input = None
            for block in response.content:
                if block.type == "tool_use" and block.name == "summarize_articles":
                    tool_input = block.input
                    break

            if tool_input:
                apply_summaries(articles, tool_input.get("summaries", []))
            else:
                logger.error(
                    "No tool_use block in summarization response — falling back to descriptions"
                )

        except Exception as e:
            logger.error(
                "Batch summarization failed: %s — falling back to descriptions", e
            )

        ensure_fallback_summaries(articles)
        logger.info("Summaries generated")
        return articles

    def extract_mentions(
        self,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> list[ArticleMentions]:
        """Extract mentions for the knowledge base with a forced tool call (ADR-0023)."""
        model: str = config.get(
            "model_filter", config.get("model", "claude-haiku-4-5-20251001")
        )
        tool = {
            "name": _extract.TOOL_NAME,
            "description": _extract.TOOL_DESCRIPTION,
            "input_schema": _extract.tool_parameters(config),
        }

        def request(system: str, prompt: str, m: str) -> Any:
            return self._client.messages.create(  # type: ignore[call-overload]
                model=m,
                max_tokens=4000,
                system=system,
                tools=[tool],
                tool_choice={"type": "tool", "name": _extract.TOOL_NAME},
                messages=[{"role": "user", "content": prompt}],
            )

        def parse(response: Any) -> dict[str, Any] | None:
            for block in response.content:
                if block.type == "tool_use" and block.name == _extract.TOOL_NAME:
                    return dict(block.input)
            return None

        return _extract.extract_in_batches(
            articles, config, model, request, parse, self._record_response_usage
        )

    def assess_impact(
        self,
        articles: list[NewsArticle],
        stakes: list[Stake],
        earlier: list[Impact],
        config: dict[str, Any],
    ) -> list[Impact]:
        """Judge impact on the stakes with a forced tool call (ADR-0034)."""
        model: str = config.get(
            "model_summarize", config.get("model", "claude-sonnet-4-20250514")
        )
        tool = {
            "name": _impact.TOOL_NAME,
            "description": _impact.TOOL_DESCRIPTION,
            "input_schema": _impact.tool_parameters(),
        }

        def request(system: str, prompt: str, m: str) -> Any:
            return self._client.messages.create(  # type: ignore[call-overload]
                model=m,
                max_tokens=4000,
                system=system,
                tools=[tool],
                tool_choice={"type": "tool", "name": _impact.TOOL_NAME},
                messages=[{"role": "user", "content": prompt}],
            )

        def parse(response: Any) -> dict[str, Any] | None:
            for block in response.content:
                if block.type == "tool_use" and block.name == _impact.TOOL_NAME:
                    return dict(block.input)
            return None

        return _impact.assess_in_batches(
            articles,
            stakes,
            earlier,
            config,
            model,
            request,
            parse,
            self._record_response_usage,
        )

    def plan_question(self, question: str, config: dict[str, Any]) -> QuestionPlan:
        """Plan the knowledge-base search with one small forced call (ADR-0032)."""
        model: str = config.get(
            "model_filter", config.get("model", "claude-haiku-4-5-20251001")
        )
        tool = {
            "name": _plan.TOOL_NAME,
            "description": _plan.TOOL_DESCRIPTION,
            "input_schema": _plan.tool_parameters(),
        }

        def request(system: str, prompt: str, m: str) -> Any:
            return self._client.messages.create(  # type: ignore[call-overload]
                model=m,
                max_tokens=800,
                system=system,
                tools=[tool],
                tool_choice={"type": "tool", "name": _plan.TOOL_NAME},
                messages=[{"role": "user", "content": prompt}],
            )

        def parse(response: Any) -> dict[str, Any] | None:
            for block in response.content:
                if block.type == "tool_use" and block.name == _plan.TOOL_NAME:
                    return dict(block.input)
            return None

        return _plan.plan_with(
            question,
            config,
            model,
            request,
            parse,
            self._record_response_usage,
        )

    def answer_question(
        self,
        question: str,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> KBAnswer:
        """Answer from the knowledge base with one forced tool call (ADR-0024)."""
        model: str = config.get(
            "model_summarize", config.get("model", "claude-sonnet-4-20250514")
        )
        tool = {
            "name": _answer.TOOL_NAME,
            "description": _answer.TOOL_DESCRIPTION,
            "input_schema": _answer.tool_parameters(),
        }

        def request(system: str, prompt: str, m: str) -> Any:
            return self._client.messages.create(  # type: ignore[call-overload]
                model=m,
                max_tokens=4000,
                system=system,
                tools=[tool],
                tool_choice={"type": "tool", "name": _answer.TOOL_NAME},
                messages=[{"role": "user", "content": prompt}],
            )

        def parse(response: Any) -> dict[str, Any] | None:
            for block in response.content:
                if block.type == "tool_use" and block.name == _answer.TOOL_NAME:
                    return dict(block.input)
            return None

        return _answer.answer_with(
            question,
            articles,
            config,
            model,
            request,
            parse,
            self._record_response_usage,
        )

    def _record_response_usage(self, model: str, response: Any) -> None:
        """Record the token counts the SDK returned with *response* (ADR-0020)."""
        counts = getattr(response, "usage", None)
        self._record_usage(
            model,
            getattr(counts, "input_tokens", None),
            getattr(counts, "output_tokens", None),
        )

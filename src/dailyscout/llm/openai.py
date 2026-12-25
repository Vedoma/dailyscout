# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""OpenAI LLM adapter.

Uses the OpenAI Python SDK with function calling for structured scoring
and summarization output.

Requires the ``openai`` extra::

    uv sync --extra openai
"""

import json
import logging
import time
from typing import Any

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

_DEFAULT_MODEL = "gpt-4o"

_FILTER_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "score_articles",
        "description": "Return relevance scores and categories for each article.",
        "parameters": {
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
                        "required": [
                            "article_number",
                            "score",
                            "category",
                            "reasoning",
                        ],
                    },
                }
            },
            "required": ["results"],
        },
    },
}

_SUMMARIZE_TOOL = {
    "type": "function",
    "function": {
        "name": "summarize_articles",
        "description": "Return 2-3 sentence summaries for each article.",
        "parameters": {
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
    },
}


class OpenAIAdapter(LLMAdapter):
    """LLM adapter backed by OpenAI Chat Completions.

    Uses ``tool_choice`` to force structured JSON output via OpenAI's
    function-calling mechanism.  Supports per-task model routing through
    ``config["model_filter"]`` and ``config["model_summarize"]``.
    """

    @classmethod
    def from_env(cls) -> "OpenAIAdapter":
        """Build from ``OPENAI_API_KEY``."""
        from ..plugins import require_env

        return cls(api_key=require_env("OPENAI_API_KEY", "OpenAI"))

    def __init__(self, api_key: str) -> None:
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise ImportError(
                "openai package is required for OpenAIAdapter. "
                'Install it with: pip install "dailyscout[openai]" (in a source checkout: uv sync --extra openai)'
            ) from exc
        self._client = OpenAI(api_key=api_key)

    def filter_and_categorize(
        self,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> list[NewsArticle]:
        """Score and categorize articles in batches using OpenAI function calling.

        Args:
            articles: Raw articles fetched from source adapters.
            config: Pipeline configuration dictionary.

        Returns:
            Top-N articles sorted by descending relevance score.

        Raises:
            No exceptions raised; failures are logged and batches skipped.
        """
        logger.info("Filtering articles with OpenAI…")

        batch_size: int = config.get("batch_size", 5)
        model: str = config.get("model_filter", config.get("model", _DEFAULT_MODEL))
        min_score: int = config.get("min_relevance_score", 5)
        max_attempts: int = config.get("retry_max_attempts", 3)
        top_n: int = config.get("top_n_stories", 10)
        sleep_s: float = config.get("batch_sleep_seconds", 1.0)

        stakes, _ = resolve_stakes(config)
        system = with_stakes(build_filter_system(config), stakes)
        function = _FILTER_TOOL["function"]
        tool = {
            **_FILTER_TOOL,
            "function": {
                **function,
                "parameters": with_marks(function["parameters"], stakes),
            },
        }
        filtered: list[NewsArticle] = []

        for i in range(0, len(articles), batch_size):
            batch = articles[i : i + batch_size]
            prompt = (
                "Analyze these tech/business articles and call the score_articles function "
                "with relevance scores and categories.\n\n"
                f"{format_articles_for_filtering(batch)}"
            )

            try:

                def _make_call(p=prompt, m=model):
                    # OpenAI SDK overloads require typed-dict tool/message
                    # params; our plain-dict schemas match at runtime but are
                    # not statically inferable as the SDK TypedDicts.
                    return self._client.chat.completions.create(  # type: ignore[call-overload]
                        model=m,
                        messages=[
                            {"role": "system", "content": system},
                            {"role": "user", "content": p},
                        ],
                        tools=[tool],
                        tool_choice={
                            "type": "function",
                            "function": {"name": "score_articles"},
                        },
                    )

                response = _call_with_retry(_make_call, max_attempts=max_attempts)
                self._record_response_usage(model, response)

                tool_call = None
                if response.choices[0].message.tool_calls:
                    tool_call = response.choices[0].message.tool_calls[0]

                if not tool_call:
                    logger.error(
                        "No tool_call in response for batch at index %d — skipping", i
                    )
                    continue

                tool_input = json.loads(tool_call.function.arguments)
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
        logger.info("Generating summaries with OpenAI…")

        model: str = config.get("model_summarize", config.get("model", _DEFAULT_MODEL))
        max_attempts: int = config.get("retry_max_attempts", 3)

        prompt = (
            "Summarize each article in 2-3 clear, informative sentences. "
            "Call the summarize_articles function with all summaries.\n\n"
            f"{format_articles_for_summarizing(articles)}"
        )

        try:

            def _make_call(p=prompt, m=model):
                # OpenAI SDK overloads require typed-dict tool/message
                # params; our plain-dict schemas match at runtime but are
                # not statically inferable as the SDK TypedDicts.
                return self._client.chat.completions.create(  # type: ignore[call-overload]
                    model=m,
                    messages=[
                        {"role": "system", "content": build_summarize_system(config)},
                        {"role": "user", "content": p},
                    ],
                    tools=[_SUMMARIZE_TOOL],
                    tool_choice={
                        "type": "function",
                        "function": {"name": "summarize_articles"},
                    },
                )

            response = _call_with_retry(_make_call, max_attempts=max_attempts)
            self._record_response_usage(model, response)

            tool_call = None
            if response.choices[0].message.tool_calls:
                tool_call = response.choices[0].message.tool_calls[0]

            if tool_call:
                tool_input = json.loads(tool_call.function.arguments)
                apply_summaries(articles, tool_input.get("summaries", []))
            else:
                logger.error(
                    "No tool_call in summarization response — falling back to descriptions"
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
        model: str = config.get("model_filter", config.get("model", _DEFAULT_MODEL))
        tool = {
            "type": "function",
            "function": {
                "name": _extract.TOOL_NAME,
                "description": _extract.TOOL_DESCRIPTION,
                "parameters": _extract.tool_parameters(config),
            },
        }

        def request(system: str, prompt: str, m: str) -> Any:
            return self._client.chat.completions.create(  # type: ignore[call-overload]
                model=m,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                tools=[tool],
                tool_choice={
                    "type": "function",
                    "function": {"name": _extract.TOOL_NAME},
                },
            )

        def parse(response: Any) -> dict[str, Any] | None:
            calls = response.choices[0].message.tool_calls
            if not calls:
                return None
            arguments = json.loads(calls[0].function.arguments)
            return arguments if isinstance(arguments, dict) else None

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
        model: str = config.get("model_summarize", config.get("model", _DEFAULT_MODEL))
        tool = {
            "type": "function",
            "function": {
                "name": _impact.TOOL_NAME,
                "description": _impact.TOOL_DESCRIPTION,
                "parameters": _impact.tool_parameters(),
            },
        }

        def request(system: str, prompt: str, m: str) -> Any:
            return self._client.chat.completions.create(  # type: ignore[call-overload]
                model=m,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                tools=[tool],
                tool_choice={
                    "type": "function",
                    "function": {"name": _impact.TOOL_NAME},
                },
            )

        def parse(response: Any) -> dict[str, Any] | None:
            calls = response.choices[0].message.tool_calls
            if not calls:
                return None
            arguments = json.loads(calls[0].function.arguments)
            return arguments if isinstance(arguments, dict) else None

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
        model: str = config.get("model_filter", config.get("model", _DEFAULT_MODEL))
        tool = {
            "type": "function",
            "function": {
                "name": _plan.TOOL_NAME,
                "description": _plan.TOOL_DESCRIPTION,
                "parameters": _plan.tool_parameters(),
            },
        }

        def request(system: str, prompt: str, m: str) -> Any:
            return self._client.chat.completions.create(  # type: ignore[call-overload]
                model=m,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                tools=[tool],
                tool_choice={
                    "type": "function",
                    "function": {"name": _plan.TOOL_NAME},
                },
            )

        def parse(response: Any) -> dict[str, Any] | None:
            calls = response.choices[0].message.tool_calls
            if not calls:
                return None
            arguments = json.loads(calls[0].function.arguments)
            return arguments if isinstance(arguments, dict) else None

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
        model: str = config.get("model_summarize", config.get("model", _DEFAULT_MODEL))
        tool = {
            "type": "function",
            "function": {
                "name": _answer.TOOL_NAME,
                "description": _answer.TOOL_DESCRIPTION,
                "parameters": _answer.tool_parameters(),
            },
        }

        def request(system: str, prompt: str, m: str) -> Any:
            return self._client.chat.completions.create(  # type: ignore[call-overload]
                model=m,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                tools=[tool],
                tool_choice={
                    "type": "function",
                    "function": {"name": _answer.TOOL_NAME},
                },
            )

        def parse(response: Any) -> dict[str, Any] | None:
            calls = response.choices[0].message.tool_calls
            if not calls:
                return None
            arguments = json.loads(calls[0].function.arguments)
            return arguments if isinstance(arguments, dict) else None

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
            getattr(counts, "prompt_tokens", None),
            getattr(counts, "completion_tokens", None),
        )

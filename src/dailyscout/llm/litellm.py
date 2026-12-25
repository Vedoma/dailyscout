# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""LiteLLM adapter - unified interface to 100+ LLM providers.

Requires the ``litellm`` extra:
    uv sync --extra litellm

The model is set via config["model"] using LiteLLM's model string format:
    "gpt-4o"                      -> OpenAI       (needs OPENAI_API_KEY)
    "claude-sonnet-4-6"           -> Anthropic    (needs ANTHROPIC_API_KEY)
    "gemini/gemini-2.0-flash"     -> Google       (needs GEMINI_API_KEY)
    "ollama/llama3.2"             -> Ollama local (no key needed)

See https://docs.litellm.ai/docs/providers for the full list.

Free / zero-cost setups
-----------------------
Fully local (Ollama - no API key, no cost):
    {
        "llm_provider":    "litellm",
        "model_filter":    "ollama/llama3.2",
        "model_summarize": "ollama/mistral",
        "batch_sleep_seconds": 0.0
    }

Free cloud tier (Groq - fast inference, generous free tier):
    {
        "llm_provider":    "litellm",
        "model_filter":    "groq/llama-3.1-8b-instant",
        "model_summarize": "groq/llama-3.3-70b-versatile",
        "batch_sleep_seconds": 2.0
    }

For Ollama: install from https://ollama.com and run `ollama pull llama3.2 mistral`.
For Groq: get a free API key at https://console.groq.com and set GROQ_API_KEY.
"""

import json
import logging
import os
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

# LiteLLM logs every call at INFO through its own handler, which sends records
# below WARNING to stdout - the stream `run --dry-run` and `report` print to.
_LITELLM_LOGGERS = ("LiteLLM", "LiteLLM Router", "LiteLLM Proxy")


def _quiet_litellm_logs() -> None:
    """Keep LiteLLM's loggers at WARNING unless the user set ``LITELLM_LOG``."""
    if "LITELLM_LOG" in os.environ:
        return
    for name in _LITELLM_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)


# LiteLLM uses the OpenAI tool-calling schema format.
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


class LiteLLMAdapter(LLMAdapter):
    """LLM adapter backed by LiteLLM (supports 100+ providers via a unified API).

    The model is selected via ``config["model"]`` using LiteLLM's provider/model
    string format (e.g. ``"ollama/llama3.2"``, ``"groq/llama-3.3-70b-versatile"``).
    No API key constructor argument is needed — LiteLLM reads provider-specific
    environment variables automatically.
    """

    def __init__(self) -> None:
        # LiteLLM downloads its model cost map from raw.githubusercontent.com
        # at import time unless told otherwise. Daily Scout uses no cost
        # tracking, and a self-hosted tool should not make an undisclosed
        # outbound call to a third party on every run, so the bundled copy is
        # used instead. A user who sets the variable themselves keeps their
        # choice - setdefault never overrides it.
        os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
        try:
            import litellm as _litellm

            self._litellm = _litellm
            _quiet_litellm_logs()
        except ImportError as exc:
            raise ImportError(
                "litellm package is required for LiteLLMAdapter. "
                'Install it with: pip install "dailyscout[litellm]" (in a source checkout: uv sync --extra litellm)'
            ) from exc

    def filter_and_categorize(
        self,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> list[NewsArticle]:
        """Score and categorize articles in batches using LiteLLM function calling.

        Args:
            articles: Raw articles fetched from source adapters.
            config: Pipeline configuration dictionary.

        Returns:
            Top-N articles sorted by descending relevance score.

        Raises:
            No exceptions raised; failures are logged and batches skipped.
        """
        logger.info("Filtering articles with LiteLLM…")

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
                    return self._litellm.completion(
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
        logger.info("Generating summaries with LiteLLM…")

        model: str = config.get("model_summarize", config.get("model", _DEFAULT_MODEL))
        max_attempts: int = config.get("retry_max_attempts", 3)

        prompt = (
            "Summarize each article in 2-3 clear, informative sentences. "
            "Call the summarize_articles function with all summaries.\n\n"
            f"{format_articles_for_summarizing(articles)}"
        )

        try:

            def _make_call(p=prompt, m=model):
                return self._litellm.completion(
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
            return self._litellm.completion(  # type: ignore[call-overload]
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
            return self._litellm.completion(  # type: ignore[call-overload]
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
            return self._litellm.completion(  # type: ignore[call-overload]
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
            return self._litellm.completion(  # type: ignore[call-overload]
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

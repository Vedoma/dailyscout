"""LiteLLM adapter — unified interface to 100+ LLM providers.

Requires the ``litellm`` extra:
    uv sync --extra litellm

The model is set via config["model"] using LiteLLM's model string format:
    "gpt-4o"                      → OpenAI       (needs OPENAI_API_KEY)
    "claude-sonnet-4-5"           → Anthropic    (needs ANTHROPIC_API_KEY)
    "gemini/gemini-1.5-pro"       → Google       (needs GEMINI_API_KEY)
    "ollama/llama3"               → Ollama local (no key needed)

See https://docs.litellm.ai/docs/providers for the full list.
"""

import json
import logging
import time
from typing import Any

from ..helpers import _call_with_retry
from ..models import NewsArticle
from .base import LLMAdapter

logger = logging.getLogger(__name__)

_DEFAULT_MODEL = "gpt-4o"

# LiteLLM uses the OpenAI tool-calling schema format.
_FILTER_TOOL = {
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
                        "required": ["article_number", "score", "category", "reasoning"],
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

_FILTER_SYSTEM = (
    "You are a news curator for a Polish/European tech ecosystem newsletter. "
    "Score and categorize each article for relevance to European tech professionals. "
    "Consider: startup funding, emerging tech, market shifts, AI/ML, SaaS, fintech, "
    "B2B tools, EU tech policy. "
    "Higher scores for: early signals, European relevance, actionable insights. "
    "Lower scores for: old news, US-only context, celebrity gossip, gaming news."
)

_SUMMARIZE_SYSTEM = (
    "You are a senior tech journalist writing for busy European tech/business professionals. "
    "Write 2-3 sentence summaries that answer: What happened? Why does it matter? Key takeaway? "
    "Be concise and factual. No fluff or marketing language."
)


class LiteLLMAdapter(LLMAdapter):
    """LLM adapter backed by LiteLLM (supports 100+ providers via a unified API)."""

    def __init__(self) -> None:
        try:
            import litellm as _litellm
            self._litellm = _litellm
        except ImportError as exc:
            raise ImportError(
                "litellm package is required for LiteLLMAdapter. "
                "Install it with: uv sync --extra litellm"
            ) from exc

    def filter_and_categorize(
        self,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> list[NewsArticle]:
        """Use LiteLLM function calling to score and categorize articles in batches."""
        logger.info("Filtering articles with LiteLLM…")

        batch_size: int = config.get("batch_size", 5)
        model: str = config.get("model", _DEFAULT_MODEL)
        min_score: int = config.get("min_relevance_score", 5)
        max_attempts: int = config.get("retry_max_attempts", 3)
        top_n: int = config.get("top_n_stories", 10)

        filtered: list[NewsArticle] = []

        for i in range(0, len(articles), batch_size):
            batch = articles[i : i + batch_size]

            articles_text = "\n\n".join(
                f"Article {idx}:\nTitle: {article.title}\n"
                f"Source: {article.source} ({article.region})\n"
                f"Description: {article.description}"
                for idx, article in enumerate(batch, 1)
            )

            prompt = (
                "Analyze these tech/business articles and call the score_articles function "
                "with relevance scores and categories.\n\n"
                f"{articles_text}"
            )

            try:
                def _make_call(p=prompt, m=model):
                    return self._litellm.completion(
                        model=m,
                        messages=[
                            {"role": "system", "content": _FILTER_SYSTEM},
                            {"role": "user", "content": p},
                        ],
                        tools=[_FILTER_TOOL],
                        tool_choice={"type": "function", "function": {"name": "score_articles"}},
                    )

                response = _call_with_retry(_make_call, max_attempts=max_attempts)

                tool_call = None
                if response.choices[0].message.tool_calls:
                    tool_call = response.choices[0].message.tool_calls[0]

                if not tool_call:
                    logger.error(
                        "No tool_call in response for batch at index %d — skipping", i
                    )
                    continue

                tool_input = json.loads(tool_call.function.arguments)

                for score_data in tool_input.get("results", []):
                    idx = score_data["article_number"] - 1
                    if idx < len(batch):
                        batch[idx].relevance_score = score_data["score"]
                        batch[idx].category = score_data["category"]
                        batch[idx].reasoning = score_data["reasoning"]

                        if (
                            score_data["category"] != "Skip"
                            and score_data["score"] >= min_score
                        ):
                            filtered.append(batch[idx])

                time.sleep(1)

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
        """Generate 2-3 sentence summaries for all articles in one batched call."""
        logger.info("Generating summaries with LiteLLM…")

        model: str = config.get("model", _DEFAULT_MODEL)
        max_attempts: int = config.get("retry_max_attempts", 3)

        articles_text = "\n\n".join(
            f"Article {idx}:\nTitle: {article.title}\n"
            f"Source: {article.source}\nDescription: {article.description}"
            for idx, article in enumerate(articles, 1)
        )

        prompt = (
            "Summarize each article in 2-3 clear, informative sentences. "
            "Call the summarize_articles function with all summaries.\n\n"
            f"{articles_text}"
        )

        try:
            def _make_call(p=prompt, m=model):
                return self._litellm.completion(
                    model=m,
                    messages=[
                        {"role": "system", "content": _SUMMARIZE_SYSTEM},
                        {"role": "user", "content": p},
                    ],
                    tools=[_SUMMARIZE_TOOL],
                    tool_choice={
                        "type": "function",
                        "function": {"name": "summarize_articles"},
                    },
                )

            response = _call_with_retry(_make_call, max_attempts=max_attempts)

            tool_call = None
            if response.choices[0].message.tool_calls:
                tool_call = response.choices[0].message.tool_calls[0]

            if tool_call:
                tool_input = json.loads(tool_call.function.arguments)
                for summary_data in tool_input.get("summaries", []):
                    idx = summary_data["article_number"] - 1
                    if idx < len(articles):
                        articles[idx].summary = summary_data["summary"]
            else:
                logger.error(
                    "No tool_call in summarization response — falling back to descriptions"
                )

        except Exception as e:
            logger.error(
                "Batch summarization failed: %s — falling back to descriptions", e
            )

        for article in articles:
            if not article.summary:
                article.summary = (article.description or "")[:200] + "…"

        logger.info("Summaries generated")
        return articles

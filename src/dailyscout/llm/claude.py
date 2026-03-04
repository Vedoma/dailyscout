"""Claude (Anthropic) LLM adapter."""

import logging
import time
from typing import Any

from anthropic import Anthropic

from ..helpers import _call_with_retry
from ..models import NewsArticle
from .base import LLMAdapter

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

_FILTER_SYSTEM = (
    "You are a news curator for a Polish/European tech ecosystem newsletter. "
    "Score and categorize each article for relevance to European tech professionals. "
    "Consider: startup funding, emerging tech, market shifts, AI/ML, SaaS, fintech, "
    "B2B tools, EU tech policy. "
    "Higher scores for: early signals, European relevance, actionable insights. "
    "Lower scores for: old news, US-only context, celebrity gossip, gaming news."
)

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

_SUMMARIZE_SYSTEM = (
    "You are a senior tech journalist writing for busy European tech/business professionals. "
    "Write 2-3 sentence summaries that answer: What happened? Why does it matter? Key takeaway? "
    "Be concise and factual. No fluff or marketing language."
)


class ClaudeAdapter(LLMAdapter):
    """LLM adapter backed by Anthropic Claude."""

    def __init__(self, api_key: str) -> None:
        self._client = Anthropic(api_key=api_key)

    def filter_and_categorize(
        self,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> list[NewsArticle]:
        """Use Claude to score and categorize articles in batches."""
        logger.info("Filtering articles with Claude…")

        batch_size: int = config.get("batch_size", 5)
        model: str = config.get("model", "claude-sonnet-4-20250514")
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
                "Analyze these tech/business articles and call the score_articles tool "
                "with relevance scores and categories.\n\n"
                f"{articles_text}"
            )

            try:

                def _make_call(p=prompt, m=model):
                    return self._client.messages.create(
                        model=m,
                        max_tokens=2000,
                        system=_FILTER_SYSTEM,
                        tools=[_FILTER_TOOL],
                        tool_choice={"type": "tool", "name": "score_articles"},
                        messages=[{"role": "user", "content": p}],
                    )

                response = _call_with_retry(_make_call, max_attempts=max_attempts)

                tool_input = None
                for block in response.content:
                    if block.type == "tool_use" and block.name == "score_articles":
                        tool_input = block.input
                        break

                if not tool_input:
                    logger.error(
                        "No tool_use block in response for batch at index %d — skipping", i
                    )
                    continue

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
        logger.info("Generating summaries with Claude…")

        model: str = config.get("model", "claude-sonnet-4-20250514")
        max_attempts: int = config.get("retry_max_attempts", 3)

        articles_text = "\n\n".join(
            f"Article {idx}:\nTitle: {article.title}\n"
            f"Source: {article.source}\nDescription: {article.description}"
            for idx, article in enumerate(articles, 1)
        )

        prompt = (
            "Summarize each article in 2-3 clear, informative sentences. "
            "Call the summarize_articles tool with all summaries.\n\n"
            f"{articles_text}"
        )

        try:

            def _make_call(p=prompt, m=model):
                return self._client.messages.create(
                    model=m,
                    max_tokens=3000,
                    system=_SUMMARIZE_SYSTEM,
                    tools=[_SUMMARIZE_TOOL],
                    tool_choice={"type": "tool", "name": "summarize_articles"},
                    messages=[{"role": "user", "content": p}],
                )

            response = _call_with_retry(_make_call, max_attempts=max_attempts)

            tool_input = None
            for block in response.content:
                if block.type == "tool_use" and block.name == "summarize_articles":
                    tool_input = block.input
                    break

            if tool_input:
                for summary_data in tool_input.get("summaries", []):
                    idx = summary_data["article_number"] - 1
                    if idx < len(articles):
                        articles[idx].summary = summary_data["summary"]
            else:
                logger.error(
                    "No tool_use block in summarization response — falling back to descriptions"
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

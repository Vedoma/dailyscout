"""Google Gemini LLM adapter.

Requires the ``gemini`` extra:
    uv sync --extra gemini
    # or: uv add google-genai
"""

import logging
from typing import Any

from ..helpers import _call_with_retry
from ..models import NewsArticle
from .base import LLMAdapter

logger = logging.getLogger(__name__)

_DEFAULT_MODEL = "gemini-2.0-flash"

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


def _build_filter_tool(types: Any) -> Any:
    """Build the score_articles tool schema using the google-genai types."""
    return types.Tool(
        function_declarations=[
            types.FunctionDeclaration(
                name="score_articles",
                description="Return relevance scores and categories for each article.",
                parameters=types.Schema(
                    type="OBJECT",
                    properties={
                        "results": types.Schema(
                            type="ARRAY",
                            items=types.Schema(
                                type="OBJECT",
                                properties={
                                    "article_number": types.Schema(type="INTEGER"),
                                    "score": types.Schema(type="INTEGER"),
                                    "category": types.Schema(
                                        type="STRING",
                                        enum=["Tech", "Business", "Skip"],
                                    ),
                                    "reasoning": types.Schema(type="STRING"),
                                },
                                required=["article_number", "score", "category", "reasoning"],
                            ),
                        )
                    },
                    required=["results"],
                ),
            )
        ]
    )


def _build_summarize_tool(types: Any) -> Any:
    """Build the summarize_articles tool schema using the google-genai types."""
    return types.Tool(
        function_declarations=[
            types.FunctionDeclaration(
                name="summarize_articles",
                description="Return 2-3 sentence summaries for each article.",
                parameters=types.Schema(
                    type="OBJECT",
                    properties={
                        "summaries": types.Schema(
                            type="ARRAY",
                            items=types.Schema(
                                type="OBJECT",
                                properties={
                                    "article_number": types.Schema(type="INTEGER"),
                                    "summary": types.Schema(type="STRING"),
                                },
                                required=["article_number", "summary"],
                            ),
                        )
                    },
                    required=["summaries"],
                ),
            )
        ]
    )


class GeminiAdapter(LLMAdapter):
    """LLM adapter backed by Google Gemini (google-genai SDK)."""

    def __init__(self, api_key: str) -> None:
        try:
            from google import genai
            from google.genai import types as genai_types
        except ImportError as exc:
            raise ImportError(
                "google-genai package is required for GeminiAdapter. "
                "Install it with: uv sync --extra gemini"
            ) from exc
        self._genai = genai
        self._types = genai_types
        self._client = genai.Client(api_key=api_key)

    def filter_and_categorize(
        self,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> list[NewsArticle]:
        """Use Gemini function calling to score and categorize articles in batches."""
        logger.info("Filtering articles with Gemini…")

        batch_size: int = config.get("batch_size", 5)
        model: str = config.get("model", _DEFAULT_MODEL)
        min_score: int = config.get("min_relevance_score", 5)
        max_attempts: int = config.get("retry_max_attempts", 3)
        top_n: int = config.get("top_n_stories", 10)

        filter_tool = _build_filter_tool(self._types)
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
                    return self._client.models.generate_content(
                        model=m,
                        contents=[{"role": "user", "parts": [{"text": p}]}],
                        config=self._types.GenerateContentConfig(
                            system_instruction=_FILTER_SYSTEM,
                            tools=[filter_tool],
                            tool_config=self._types.ToolConfig(
                                function_calling_config=self._types.FunctionCallingConfig(
                                    mode="ANY",
                                    allowed_function_names=["score_articles"],
                                )
                            ),
                        ),
                    )

                response = _call_with_retry(_make_call, max_attempts=max_attempts)

                tool_input = None
                part = response.candidates[0].content.parts[0]
                if part.function_call:
                    tool_input = dict(part.function_call.args)

                if not tool_input:
                    logger.error(
                        "No function_call in response for batch at index %d — skipping", i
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
        logger.info("Generating summaries with Gemini…")

        model: str = config.get("model", _DEFAULT_MODEL)
        max_attempts: int = config.get("retry_max_attempts", 3)

        summarize_tool = _build_summarize_tool(self._types)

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
                return self._client.models.generate_content(
                    model=m,
                    contents=[{"role": "user", "parts": [{"text": p}]}],
                    config=self._types.GenerateContentConfig(
                        system_instruction=_SUMMARIZE_SYSTEM,
                        tools=[summarize_tool],
                        tool_config=self._types.ToolConfig(
                            function_calling_config=self._types.FunctionCallingConfig(
                                mode="ANY",
                                allowed_function_names=["summarize_articles"],
                            )
                        ),
                    ),
                )

            response = _call_with_retry(_make_call, max_attempts=max_attempts)

            tool_input = None
            part = response.candidates[0].content.parts[0]
            if part.function_call:
                tool_input = dict(part.function_call.args)

            if tool_input:
                for summary_data in tool_input.get("summaries", []):
                    idx = summary_data["article_number"] - 1
                    if idx < len(articles):
                        articles[idx].summary = summary_data["summary"]
            else:
                logger.error(
                    "No function_call in summarization response — falling back to descriptions"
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

"""Shared prompts and helpers used by all LLM adapters."""

from typing import Any

from ..models import NewsArticle

# System prompts (defaults — used when no user_context is configured)
FILTER_SYSTEM = (
    "You are a news curator for a Polish/European tech ecosystem newsletter. "
    "Score and categorize each article for relevance to European tech professionals. "
    "Consider: startup funding, emerging tech, market shifts, AI/ML, SaaS, fintech, "
    "B2B tools, EU tech policy. "
    "Higher scores for: early signals, European relevance, actionable insights. "
    "Lower scores for: old news, US-only context, celebrity gossip, gaming news."
)

SUMMARIZE_SYSTEM = (
    "You are a senior tech journalist writing for busy European tech/business professionals. "
    "Write 2-3 sentence summaries that answer: What happened? Why does it matter? Key takeaway? "
    "Be concise and factual. No fluff or marketing language."
)


def build_filter_system(config: dict[str, Any]) -> str:
    """Return a filter system prompt, customised by user_context if present."""
    ctx = config.get("user_context", {})
    if not ctx:
        return FILTER_SYSTEM
    industry = ctx.get("industry", "tech")
    region = ctx.get("region", "global")
    focus = ctx.get("focus", "market shifts, emerging tech, competitive signals")
    return (
        f"You are a news curator for a professional working in: {industry}. "
        f"Region focus: {region}. "
        f"Prioritise: {focus}. "
        "Score higher for: early signals, actionable insights, direct industry relevance. "
        "Score lower for: unrelated sectors, celebrity news, old announcements."
    )


def build_summarize_system(config: dict[str, Any]) -> str:
    """Return a summarize system prompt, customised by user_context if present."""
    ctx = config.get("user_context", {})
    if not ctx:
        return SUMMARIZE_SYSTEM
    industry = ctx.get("industry", "tech")
    return (
        f"You are a senior analyst writing for busy {industry} professionals. "
        "Write 2-3 sentence summaries that answer: What happened? Why does it matter? Key takeaway? "
        "Be concise and factual. No fluff or marketing language."
    )


# Prompt formatters
def format_articles_for_filtering(
    articles: list[NewsArticle], start_idx: int = 1
) -> str:
    """Format a batch of articles for the filter/score prompt."""
    return "\n\n".join(
        f"Article {idx}:\nTitle: {article.title}\n"
        f"Source: {article.source} ({article.region})\n"
        f"Description: {article.description}"
        for idx, article in enumerate(articles, start_idx)
    )


def format_articles_for_summarizing(
    articles: list[NewsArticle], start_idx: int = 1
) -> str:
    """Format articles for the summarization prompt."""
    return "\n\n".join(
        f"Article {idx}:\nTitle: {article.title}\n"
        f"Source: {article.source}\nDescription: {article.description}"
        for idx, article in enumerate(articles, start_idx)
    )


# Post-processing helpers
def apply_scores_to_batch(
    batch: list[NewsArticle],
    results: list[dict],
    min_score: int,
) -> list[NewsArticle]:
    """Apply score/category/reasoning from tool output to the batch.

    Returns articles that passed the score and category filter.
    """
    passed: list[NewsArticle] = []
    for score_data in results:
        idx = score_data["article_number"] - 1
        if idx < len(batch):
            batch[idx].relevance_score = score_data["score"]
            batch[idx].category = score_data["category"]
            batch[idx].reasoning = score_data["reasoning"]

            if score_data["category"] != "Skip" and score_data["score"] >= min_score:
                passed.append(batch[idx])
    return passed


def apply_summaries(articles: list[NewsArticle], summaries: list[dict]) -> None:
    """Write summary strings from tool output back onto articles (in-place)."""
    for summary_data in summaries:
        idx = summary_data["article_number"] - 1
        if idx < len(articles):
            articles[idx].summary = summary_data["summary"]


def ensure_fallback_summaries(articles: list[NewsArticle]) -> None:
    """Set a description-based fallback for any article still missing a summary."""
    for article in articles:
        if not article.summary:
            article.summary = (article.description or "")[:200] + "…"

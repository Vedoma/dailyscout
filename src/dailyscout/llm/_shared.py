# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Shared prompts and helpers used by all LLM adapters.

Contains system-prompt builders, article formatters, and post-processing
helpers that are common across every LLM adapter implementation.
"""

from typing import Any

from ..models import NewsArticle

# Default prompts, used when the configuration describes no reader (ADR-0013).
#
# Deliberately neutral. Until M3 the unconfigured default judged every reader as
# "a Polish/European tech ecosystem newsletter" audience and scored "US-only
# context" down, so a reader who never configured anything got one country's
# priorities imposed on them. A specific audience is now expressed as a profile.
FILTER_SYSTEM = (
    "You are a news curator for a professional reader. "
    "Score and categorize each article for its general interest to someone following "
    "technology and business developments. "
    "Higher scores for: substantive developments, early signals, actionable insights. "
    "Lower scores for: old news, promotional content, celebrity gossip, minor product updates. "
    "Do not favour any particular country, region or industry."
)

SUMMARIZE_SYSTEM = (
    "You are a senior analyst writing for busy professionals. "
    "Write 2-3 sentence summaries that answer: What happened? Why does it matter? Key takeaway? "
    "Be concise and factual. No fluff or marketing language."
)


def build_filter_system(config: dict[str, Any]) -> str:
    """Return a filter system prompt, customised by ``user_context`` if present.

    Args:
        config: Pipeline configuration.  If ``config["user_context"]`` exists,
            its ``industry``, ``region``, and ``focus`` keys are interpolated
            into the prompt.

    Returns:
        A system prompt string instructing the LLM how to score articles.
    """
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
    """Return a summarize system prompt, customised by ``user_context`` if present.

    Args:
        config: Pipeline configuration.  Uses ``config["user_context"]["industry"]``
            when available to tailor the journalist persona.

    Returns:
        A system prompt string instructing the LLM how to summarize articles.
    """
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
    """Format a batch of articles for the filter/score prompt.

    Args:
        articles: Articles to include in the prompt text.
        start_idx: Starting article number (1-based) for the numbered list.

    Returns:
        Multi-line string with title, source, region, and description per article.
    """
    return "\n\n".join(
        f"Article {idx}:\nTitle: {article.title}\n"
        f"Source: {article.source} ({article.region})\n"
        f"Description: {article.description}"
        for idx, article in enumerate(articles, start_idx)
    )


def format_articles_for_summarizing(
    articles: list[NewsArticle], start_idx: int = 1
) -> str:
    """Format articles for the summarization prompt.

    Args:
        articles: Articles to include in the prompt text.
        start_idx: Starting article number (1-based) for the numbered list.

    Returns:
        Multi-line string with title, source, and description per article.
    """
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
    """Apply score/category/reasoning from LLM tool output to the batch.

    Each item in *results* is matched to the corresponding article via
    ``article_number`` (1-based).  Articles categorized as ``"Skip"`` or
    scoring below *min_score* are excluded from the returned list.

    Args:
        batch: The article batch that was sent to the LLM.
        results: Parsed tool-call output with ``article_number``, ``score``,
            ``category``, and ``reasoning`` keys.
        min_score: Minimum relevance score for an article to be kept.

    Returns:
        Articles from *batch* that passed the score and category filter.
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
    """Write summary strings from LLM tool output back onto articles (in-place).

    Args:
        articles: Articles whose ``summary`` attribute will be set.
        summaries: Parsed tool-call output with ``article_number`` and
            ``summary`` keys.
    """
    for summary_data in summaries:
        idx = summary_data["article_number"] - 1
        if idx < len(articles):
            articles[idx].summary = summary_data["summary"]


def ensure_fallback_summaries(articles: list[NewsArticle]) -> None:
    """Set a description-based fallback for any article still missing a summary.

    Args:
        articles: Articles to check.  Any article with a falsy ``summary``
            gets a truncated ``description`` (first 200 chars) as a fallback.
    """
    for article in articles:
        if not article.summary:
            article.summary = (article.description or "")[:200] + "…"

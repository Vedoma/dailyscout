# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Data models for Daily Scout."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class NewsArticle:
    """A news article fetched from a source adapter.

    Attributes:
        title: Headline of the article.
        link: URL to the full article.
        description: Plain-text snippet (HTML stripped, max 500 chars).
        published: Publication date string as provided by the feed.
        source: Human-readable name of the feed (e.g. ``"TechCrunch"``).
        region: Geographic region key (e.g. ``"EMEA"``, ``"APAC"``).
        relevance_score: LLM-assigned score from 0 (irrelevant) to 10 (critical).
            Populated by :meth:`LLMAdapter.filter_and_categorize`.
        category: LLM-assigned category (``"Tech"``, ``"Business"``, or ``"Skip"``).
            Populated by :meth:`LLMAdapter.filter_and_categorize`.
        reasoning: LLM-provided explanation for the assigned score.
            Populated by :meth:`LLMAdapter.filter_and_categorize`.
        summary: Two-to-three sentence summary of the article.
            Populated by :meth:`LLMAdapter.generate_summaries`.
        text: The article's own text: its feed's content (ADR-0027), or its
            page's when ``fetch_article_text`` is on (ADR-0017). Capped at
            ``article_text_max_chars``, and kept with the article in the
            store (ADR-0027).
    """

    title: str
    link: str
    description: str
    published: str
    source: str
    region: str
    relevance_score: int = 0
    category: Optional[str] = None
    reasoning: Optional[str] = None
    summary: Optional[str] = None
    text: Optional[str] = None

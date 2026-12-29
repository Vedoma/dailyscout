# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Data models for Daily Scout."""

from dataclasses import dataclass, field
from datetime import date, datetime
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
        stakes: Names of the reader's stakes it may concern (ADR-0034), whatever
            its score. Populated by :meth:`LLMAdapter.filter_and_categorize`.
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
    stakes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Stake:
    """Something the reader could lose or gain by, as they declare it (ADR-0034).

    Attributes:
        name: What the reader calls it; shown in every message about it.
        about: What it is, in the reader's words.
        depends_on: Rules, suppliers, places, people or conditions it rests on.
        changes_if: What would make the reader change the plan.
        until: The last day it is watched; ``None`` until removed.
    """

    name: str
    about: str
    depends_on: tuple[str, ...] = ()
    changes_if: tuple[str, ...] = ()
    until: Optional[date] = None


@dataclass
class Impact:
    """One event that affects one stake, as judged from articles (ADR-0034).

    Attributes:
        stake: Name of the stake affected.
        level: ``"direct"`` or ``"possible"``. In what
            :meth:`LLMAdapter.assess_impact` returns, also ``"none"``: an article
            set aside, with the reason in ``effect`` and no stake.
        effect: How the stake is affected, in one sentence.
        articles: Every article reporting the event, the one quoted first.
        quote: A passage found in one of the articles, in its own words; ``None`` when the
            model's quote was not found there, so it is never shown.
        confirmed: Whether ``quote`` was found by code.
        repeats: Id of the recorded impact this adds nothing to, if any.
        replaces: Id of the recorded impact this shows has now happened: it was
            only possible then. While that one is untold it becomes a report of
            this one, so the reader is not told both.
        id: Set by the store.
        found_at: When it was recorded; set by the store.
        told_at: When the reader was told, if they were.
        told_by: ``"alert"`` or ``"digest"``, once told.
    """

    stake: str
    level: str
    effect: str
    articles: list[NewsArticle] = field(default_factory=list)
    quote: Optional[str] = None
    confirmed: bool = False
    repeats: Optional[int] = None
    replaces: Optional[int] = None
    id: Optional[int] = None
    found_at: Optional[datetime] = None
    told_at: Optional[datetime] = None
    told_by: Optional[str] = None


#: What became of an article marked for a stake (ADR-0034).
CHECK_OUTCOMES = ("impact", "aside", "pending")


@dataclass
class ImpactCheck:
    """What became of one article marked for a stake (ADR-0034).

    Attributes:
        link: The article's link.
        stakes: Names of the stakes it was marked for.
        outcome: ``"impact"``, ``"aside"`` (a near miss, with its ``reason``)
            or ``"pending"`` (not judged yet, so the next run tries again).
        reason: Why it was set aside.
        article: The article itself: kept by the store only while pending;
            for a near miss read back, its title, source and date.
        checked_at: When it was recorded, or, while pending, first recorded as
            pending; set by the store.
    """

    link: str
    stakes: list[str]
    outcome: str
    reason: str = ""
    article: Optional[NewsArticle] = None
    checked_at: Optional[datetime] = None


@dataclass(frozen=True)
class SourceCheck:
    """Whether one source answered in one fetch (ADR-0036).

    Attributes:
        name: What the reader knows it by, such as a feed's name.
        answered: Whether it gave a usable answer, new articles or not.
        articles: How many articles it gave.
        problem: Why it did not answer, in a few words.
    """

    name: str
    answered: bool
    articles: int = 0
    problem: str = ""


@dataclass
class Coverage:
    """What one run looked at, counted by code (ADR-0036).

    ``articles_new``, ``articles_unscored``, ``over_limit`` and ``unjudged`` count
    an article in the first run it applies to, so that adding up runs that try it
    again does not count it twice. ``articles_tried``, ``articles_scored``,
    ``marked`` and ``judged`` count what this run did.
    """

    at: Optional[datetime] = None
    sources: list[SourceCheck] = field(default_factory=list)
    articles_read: int = 0
    articles_new: int = 0
    articles_tried: int = 0
    articles_scored: int = 0
    articles_unscored: int = 0
    marked: int = 0
    judged: int = 0
    over_limit: int = 0
    unjudged: int = 0
    direct: int = 0
    possible: int = 0
    near_misses: int = 0


@dataclass
class Briefing:
    """What one message to the reader says (ADR-0035).

    An alert holds impacts, a digest impacts and articles, and a quiet note
    only the statement of what was checked.

    Attributes:
        title: The message's heading.
        impacts: What affects the reader's stakes, shown first.
        articles: The digest's stories, without those shown under an impact.
        coverage: What was checked (ADR-0036), in plain sentences, one
            paragraph per line.
    """

    title: str
    impacts: list[Impact] = field(default_factory=list)
    articles: list[NewsArticle] = field(default_factory=list)
    coverage: str = ""

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""What a briefing says, before each platform marks it up (ADR-0035).

The order, the words for a level and which links may be clicked are decided
here once, so the four adapters say the same. Every text comes out on one line:
a line break in a title or a quote could otherwise start a line that looks like
an impact of its own (``@AC-impact-10``). Escaping stays with the adapters.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from ..models import Briefing, Impact, NewsArticle
from ..safe_text import is_web_link

#: Shown where a quote would be, when the model's was not in the article.
NO_QUOTE = "No sentence in the articles was found to support this."

#: Longest title, source and link shown under an impact. An impact stays untold
#: until a message holding it is accepted, so one oversized field would get
#: every later message refused as well.
MAX_TITLE = 200
MAX_SOURCE = 100
MAX_LINK = 2000


@dataclass(frozen=True)
class Report:
    """One article reporting an event.

    ``where`` is its source in brackets after a space, or empty; ``link`` is
    ``None`` unless it is safe to click.
    """

    title: str
    where: str
    link: str | None


@dataclass(frozen=True)
class Entry:
    """One impact, in the words every platform uses.

    ``quote`` is in quotation marks, and ``None`` when there is none to show;
    :data:`NO_QUOTE` is said instead.
    """

    level: str
    effect: str
    quote: str | None
    count: str
    reports: tuple[Report, ...]


def one_line(text: str | None, limit: int | None = None) -> str:
    """*text* on one line, cut to *limit* characters."""
    line = " ".join((text or "").split())
    return line if limit is None or len(line) <= limit else line[: limit - 1] + "…"


def by_stake(impacts: list[Impact]) -> list[tuple[str, list[Entry]]]:
    """Each stake's name with its impacts, direct ones first (ADR-0034)."""
    ordered = sorted(impacts, key=lambda i: i.level != "direct")
    groups: dict[str, list[Entry]] = {}
    for impact in ordered:
        groups.setdefault(one_line(impact.stake), []).append(_entry(impact))
    return list(groups.items())


def stories(briefing: Briefing) -> list[NewsArticle]:
    """The briefing's articles, with every shown text on one line."""
    return [
        replace(
            a,
            title=one_line(a.title),
            summary=one_line(a.summary),
            source=one_line(a.source),
        )
        for a in briefing.articles
    ]


def statement(briefing: Briefing) -> list[str]:
    """The coverage statement's paragraphs."""
    return [one_line(p) for p in briefing.coverage.splitlines() if p.strip()]


def _entry(impact: Impact) -> Entry:
    level = "Direct impact" if impact.level == "direct" else "Possible impact"
    quoted = impact.confirmed and impact.quote
    count = len(impact.articles)
    return Entry(
        level=level if quoted else f"{level}, unconfirmed",
        effect=one_line(impact.effect),
        quote=f"“{one_line(impact.quote)}”" if quoted else None,
        count=f"Reported by {count} article{'' if count == 1 else 's'}:",
        reports=tuple(_report(a) for a in impact.articles),
    )


def _report(article: NewsArticle) -> Report:
    link = (article.link or "").strip()
    source = one_line(article.source, MAX_SOURCE)
    return Report(
        title=one_line(article.title, MAX_TITLE) or "Untitled",
        where=f" ({source})" if source else "",
        link=link if is_web_link(link) and len(link) <= MAX_LINK else None,
    )

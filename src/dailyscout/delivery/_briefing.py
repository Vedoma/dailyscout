# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""What a briefing says, before each platform marks it up (ADR-0035).

The order, the words for a level and which links may be clicked are decided
here once, so the four adapters say the same. Every text comes out on one line:
a line break in a title or a quote could otherwise start a line that looks like
an impact of its own (``@AC-impact-10``). Escaping stays with the adapters.
"""

from __future__ import annotations

import json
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

#: Most articles listed under an impact, and the room they may take, for the same
#: reason: one event reported by dozens of outlets must not outgrow a message.
MAX_REPORTS = 10
MAX_REPORTS_BYTES = 8_000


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


def report_size(article: NewsArticle) -> int:
    """About how many bytes *article* takes in Teams, its markup included."""
    texts = [
        one_line(article.title, MAX_TITLE),
        one_line(article.source, MAX_SOURCE),
        article.link if len(article.link or "") <= MAX_LINK else "",
    ]
    return len(json.dumps(texts)) + 200


def shown_reports(articles: list[NewsArticle]) -> list[NewsArticle]:
    """The first of *articles* that an impact has room to list, at least one."""
    shown: list[NewsArticle] = []
    room = MAX_REPORTS_BYTES
    for article in articles[:MAX_REPORTS]:
        room -= report_size(article)
        if shown and room < 0:
            break
        shown.append(article)
    return shown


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
    shown = shown_reports(impact.articles)
    listed = f", {len(shown)} of them listed" if len(shown) < count else ""
    return Entry(
        level=level if quoted else f"{level}, unconfirmed",
        effect=one_line(impact.effect),
        quote=f"“{one_line(impact.quote)}”" if quoted else None,
        count=f"Reported by {count} article{'' if count == 1 else 's'}{listed}:",
        reports=tuple(_report(a) for a in shown),
    )


def _report(article: NewsArticle) -> Report:
    link = (article.link or "").strip()
    source = one_line(article.source, MAX_SOURCE)
    return Report(
        title=one_line(article.title, MAX_TITLE) or "Untitled",
        where=f" ({source})" if source else "",
        link=link if is_web_link(link) and len(link) <= MAX_LINK else None,
    )

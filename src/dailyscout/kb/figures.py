# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""What an answer is based on, counted by code (ADR-0032, 3. Figures).

Computed from the selected articles alone, before the model is asked, so no
answer can change them (``@AC-research-5``). They are shown to the reader and
given to the model as data.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .areas import AREAS
from .select import KBDocument

#: How many of the most named topics the figures list.
TOP_TOPICS = 8


@dataclass(frozen=True)
class Figures:
    """Counts about a selection of articles."""

    articles: int
    earliest: str | None
    latest: str | None
    #: (area, articles concerning it), in area order, areas with none left out
    by_area: list[tuple[str, int]] = field(default_factory=list)
    #: articles concerning no known area
    no_area: int = 0
    #: areas the question named that no selected article concerns
    missing: list[str] = field(default_factory=list)
    #: (topic, articles naming it), most named first
    topics: list[tuple[str, int]] = field(default_factory=list)


def figures(selected: list[KBDocument], asked: list[str] | None = None) -> Figures:
    """Count *selected*; *asked* are the areas the question named, if any."""
    dates = sorted(
        d.citation.delivered_at[:10] for d in selected if d.citation.delivered_at
    )
    areas = Counter(area for d in selected for area in d.areas)
    topic_counts: Counter[str] = Counter()
    spelling: dict[str, Counter[str]] = {}
    for document in selected:
        for key in dict.fromkeys(
            " ".join(n.split()).casefold() for n, _ in document.topics
        ):
            topic_counts[key] += 1
        for name, _ in document.topics:
            spelling.setdefault(" ".join(name.split()).casefold(), Counter())[name] += 1
    ranked = sorted(topic_counts.items(), key=lambda item: (-item[1], item[0]))
    return Figures(
        articles=len(selected),
        earliest=dates[0] if dates else None,
        latest=dates[-1] if dates else None,
        by_area=[(area, areas[area]) for area in AREAS if areas[area]],
        no_area=sum(1 for d in selected if not d.areas),
        missing=[area for area in (asked or []) if not areas[area]],
        topics=[
            (min(spelling[key], key=lambda s: (-spelling[key][s], s)), count)
            for key, count in ranked[:TOP_TOPICS]
        ],
    )


def _articles(count: int) -> str:
    return f"{count} article" + ("" if count == 1 else "s")


def describe(f: Figures) -> str:
    """The figures as one paragraph of plain text."""
    if not f.articles:
        return "Based on no articles."
    text = f"Based on {_articles(f.articles)}"
    if f.earliest and f.latest:
        text += (
            f" read on {f.earliest}"
            if f.earliest == f.latest
            else f" read {f.earliest} to {f.latest}"
        )
    parts = [f"{area} {count}" for area, count in f.by_area]
    # Only beside known areas: a store extracted before places has none at all.
    if f.no_area and parts:
        parts.append(f"no known area {f.no_area}")
    text += (": " + ", ".join(parts) + ".") if parts else "."
    if f.missing:
        text += " No articles concern " + " or ".join(f.missing) + "."
    return text

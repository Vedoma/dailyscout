# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Select the stored articles a question is answered from (ADR-0024).

Pure and deterministic: no model, no clock, no disk. The same snapshot, texts
and question always select the same articles in the same order, which is what
lets ``kb ask`` and the MCP server's ``search`` agree, and lets a question that
matches nothing cost nothing (``@AC-ask-3``).

Ranking is BM25 over case-folded word tokens. An organisation named in the
question puts all its articles first, because a question about a tracked
organisation should be answered from everything said about it (``@AC-ask-1``).
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from ..llm.base import QuestionPlan
from ..models import NewsArticle
from ..store.base import KBCitation, KBSnapshot
from .areas import areas_of

K1 = 1.2
B = 0.75
#: How much a word from the plan counts against one from the question (ADR-0032).
PLAN_WEIGHT = 0.5


@dataclass
class KBDocument:
    """One cited article and everything stored about it."""

    citation: KBCitation
    #: (organisation name, statement), in stored order
    statements: list[tuple[str, str]] = field(default_factory=list)
    themes: list[str] = field(default_factory=list)
    #: (topic, statement) and (place, statement), in stored order (ADR-0031)
    topics: list[tuple[str, str]] = field(default_factory=list)
    places: list[tuple[str, str]] = field(default_factory=list)
    #: while the article's history is retained (``kb_article_texts``)
    summary: str | None = None
    reason: str | None = None

    @property
    def areas(self) -> list[str]:
        """The world areas of the article's places, in area order (ADR-0031)."""
        return areas_of([name for name, _ in self.places])

    def text(self) -> str:
        """Everything retrieval may match, as one string."""
        parts = [self.citation.title, self.citation.source or ""]
        for name, statement in self.statements + self.topics + self.places:
            parts += [name, statement]
        parts += self.themes
        parts += [self.summary or "", self.reason or ""]
        return "\n".join(parts)

    def to_article(self) -> NewsArticle:
        """The article as the model is given it.

        The statements (organisations, then topics and places) travel in
        ``description`` and the areas in ``region``; the summary and reason
        are empty once the article's history has been pruned.
        """
        citation = self.citation
        lines = [f"{name}: {text}" for name, text in self.statements]
        lines += [f"Topic {name}: {text}" for name, text in self.topics]
        lines += [f"Place {name}: {text}" for name, text in self.places]
        return NewsArticle(
            title=citation.title,
            link=citation.link,
            description="\n".join(lines),
            # The day it was read when the feed gave no date, so the model can
            # tell recent from old (ADR-0032).
            published=citation.published or citation.delivered_at[:10],
            source=citation.source or "",
            region=", ".join(self.areas),
            summary=self.summary or "",
            reasoning=self.reason or "",
        )


def tokens(text: str) -> list[str]:
    """Case-folded Unicode word tokens."""
    return re.findall(r"\w+", text.casefold())


def documents(
    snapshot: KBSnapshot,
    texts: dict[str, tuple[str | None, str | None]] | None = None,
) -> list[KBDocument]:
    """One document per citation, in link order."""
    texts = texts or {}
    by_link: dict[str, KBDocument] = {}
    for citation in sorted(snapshot.citations, key=lambda c: c.link):
        summary, reason = texts.get(citation.link, (None, None))
        by_link[citation.link] = KBDocument(citation, summary=summary, reason=reason)
    for mention in snapshot.mentions:
        document = by_link.get(mention.link)
        if document is None:
            continue
        if mention.kind == "organisation":
            document.statements.append((mention.name, mention.statement))
        elif mention.kind == "theme" and mention.name not in document.themes:
            document.themes.append(mention.name)
        elif mention.kind == "topic":
            document.topics.append((mention.name, mention.statement))
        elif mention.kind == "place":
            document.places.append((mention.name, mention.statement))
    return list(by_link.values())


def _contains(haystack: list[str], needle: list[str]) -> bool:
    """Whether *needle* occurs in *haystack* as consecutive whole tokens."""
    width = len(needle)
    return width > 0 and any(
        haystack[i : i + width] == needle for i in range(len(haystack) - width + 1)
    )


def _newest_first(docs: list[KBDocument]) -> list[KBDocument]:
    ordered = sorted(docs, key=lambda d: d.citation.link)
    return sorted(ordered, key=lambda d: d.citation.delivered_at, reverse=True)


def select(
    docs: list[KBDocument],
    question: str,
    limit: int,
    plan: QuestionPlan | None = None,
    now: datetime | None = None,
) -> list[KBDocument]:
    """Return at most *limit* documents for *question*, best first.

    Articles of every organisation named in the question come first, newest
    first; the rest follow by BM25 score, ties newest first and then by link.
    A document sharing no token with the question (or the plan) is never
    selected.

    With a *plan* (ADR-0032): its terms count at half the weight of the
    question's own words; with ``since_days`` and *now*, articles read within
    that many days come before older ones; and when it names two or more
    areas, each gets an equal share of the slots, filled by rank from the
    articles concerning it, the rest going to the best remaining.
    """
    asked = tokens(question)
    weights = {term: 1.0 for term in asked}
    if plan is not None:
        for term in tokens(" ".join(plan.terms)):
            weights.setdefault(term, PLAN_WEIGHT)
    if not weights or not docs or limit < 1:
        return []

    # Organisations named in the question, as whole words, ignoring case.
    named = {
        name.casefold()
        for document in docs
        for name, _ in document.statements
        if _contains(asked, tokens(name))
    }
    first = _newest_first(
        [
            document
            for document in docs
            if any(name.casefold() in named for name, _ in document.statements)
        ]
    )

    bags = [Counter(tokens(document.text())) for document in docs]
    lengths = [sum(bag.values()) for bag in bags]
    average = sum(lengths) / len(lengths) or 1.0
    frequency = Counter(term for bag in bags for term in weights if term in bag)
    total = len(docs)
    idf = {
        term: math.log((total - n + 0.5) / (n + 0.5) + 1)
        for term, n in frequency.items()
    }

    scored: list[tuple[float, KBDocument]] = []
    chosen = {id(document) for document in first}
    for document, bag, length in zip(docs, bags, lengths, strict=True):
        if id(document) in chosen:
            continue
        score = 0.0
        for term in sorted(weights):
            count = bag.get(term, 0)
            if count:
                score += (
                    weights[term]
                    * idf[term]
                    * (count * (K1 + 1) / (count + K1 * (1 - B + B * length / average)))
                )
        if score > 0:
            scored.append((score, document))

    rest = [document for _, document in scored]
    rest = _newest_first(rest)
    score_of = {id(document): score for score, document in scored}
    rest.sort(key=lambda d: score_of[id(d)], reverse=True)
    ranked = first + rest

    if plan is not None and plan.since_days and now is not None:
        cutoff = now - timedelta(days=plan.since_days)
        recent = [d for d in ranked if _seen(d) >= cutoff]
        ranked = recent + [d for d in ranked if _seen(d) < cutoff]
    return _share(ranked, _asked_areas(plan), limit)


def _seen(document: KBDocument) -> datetime:
    """When the article was delivered or kept; the distant past if unreadable."""
    try:
        moment = datetime.fromisoformat(document.citation.delivered_at)
    except ValueError:
        return datetime.min.replace(tzinfo=timezone.utc)
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _asked_areas(plan: QuestionPlan | None) -> list[str]:
    """The areas to share slots between: two or more, or none (ADR-0032)."""
    if plan is None:
        return []
    areas = list(plan.areas)
    if plan.focus_area and plan.focus_area not in areas:
        areas.append(plan.focus_area)
    return areas if len(areas) >= 2 else []


def _share(ranked: list[KBDocument], areas: list[str], limit: int) -> list[KBDocument]:
    """The first *limit* of *ranked*, each of *areas* given an equal share first.

    An area's share is filled by rank from the documents concerning it; what an
    area cannot fill goes to the best remaining documents. The result keeps
    the ranked order, so it stays deterministic.
    """
    if not areas:
        return ranked[:limit]
    share = max(1, limit // len(areas))
    taken: set[int] = set()
    for area in areas:
        picked = 0
        for document in ranked:
            if picked == share or len(taken) == limit:
                break
            if id(document) not in taken and area in document.areas:
                taken.add(id(document))
                picked += 1
    for document in ranked:
        if len(taken) == limit:
            break
        taken.add(id(document))
    return [document for document in ranked if id(document) in taken]

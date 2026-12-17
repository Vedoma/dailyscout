# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""What is rising: ``dailyscout kb trends`` (ADR-0032, 6. Trends).

Counted, never guessed: for a window W, the distinct articles read in the last
W and in the W before that name each topic and each organisation, and what
rose most comes first. No model is called (``@AC-research-7``). :func:`trends`
is pure, given the documents and the time, so the command and the MCP server's
``trends`` tool return the same result (``@AC-research-9``).
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

import click

from ..config import ConfigError, load_config
from ..safe_text import is_web_link
from ..store.base import ArticleStore
from .ask import AskError, open_store, plain
from .select import KBDocument, documents, select

logger = logging.getLogger(__name__)

#: A topic or organisation is listed once this many recent articles name it.
MIN_RECENT = 2
#: Each listed item shows this many of its most recent articles.
LATEST = 3


@dataclass
class Trend:
    """One topic or organisation, with its counts and its latest articles."""

    kind: str  # "topic" or "organisation"
    name: str
    recent: int
    earlier: int
    latest: list[KBDocument] = field(default_factory=list)

    @property
    def rise(self) -> int:
        return self.recent - self.earlier


@dataclass
class TrendReport:
    """What ``kb trends`` shows: the window, what was counted, and the trends."""

    since: timedelta
    now: datetime
    counted: int
    topics: list[Trend] = field(default_factory=list)
    organisations: list[Trend] = field(default_factory=list)
    about: str | None = None
    area: str | None = None


def _when(document: KBDocument) -> datetime | None:
    try:
        moment = datetime.fromisoformat(document.citation.delivered_at)
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _key(name: str) -> str:
    return " ".join(name.split()).casefold()


def trends(
    docs: list[KBDocument],
    now: datetime,
    since: timedelta,
    about: str | None = None,
    area: str | None = None,
    limit: int = 15,
) -> TrendReport:
    """Rank topics and organisations by how much more recent articles name them.

    Only articles read within the last two windows count; ``about`` keeps those
    its words select, and ``area`` those concerning that area
    (``@AC-research-8``). Ties go to the larger recent count, then the name.
    """
    if about:
        chosen = {id(d) for d in select(docs, about, len(docs))}
        docs = [d for d in docs if id(d) in chosen]
    if area:
        docs = [d for d in docs if area in d.areas]
    start, middle = now - 2 * since, now - since
    windowed: list[tuple[datetime, KBDocument]] = []
    for document in docs:
        moment = _when(document)
        if moment is not None and start < moment <= now:
            windowed.append((moment, document))

    report = TrendReport(
        since=since, now=now, counted=len(windowed), about=about, area=area
    )
    for kind, names_of in (
        ("topic", lambda d: [name for name, _ in d.topics]),
        ("organisation", lambda d: [name for name, _ in d.statements]),
    ):
        recent: dict[str, set[str]] = defaultdict(set)
        earlier: dict[str, set[str]] = defaultdict(set)
        spellings: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        articles: dict[str, list[tuple[datetime, KBDocument]]] = defaultdict(list)
        for moment, document in windowed:
            link = document.citation.link
            for name in dict.fromkeys(_key(n) for n in names_of(document)):
                (recent if moment > middle else earlier)[name].add(link)
                if moment > middle:
                    articles[name].append((moment, document))
            for name in names_of(document):
                spellings[_key(name)][name] += 1
        found = [
            Trend(
                kind=kind,
                name=min(spellings[key], key=lambda s: (-spellings[key][s], s)),
                recent=len(recent[key]),
                earlier=len(earlier.get(key, ())),
                latest=[
                    d
                    for _, d in sorted(
                        articles[key],
                        key=lambda pair: (pair[0], pair[1].citation.link),
                        reverse=True,
                    )[:LATEST]
                ],
            )
            for key in recent
            if len(recent[key]) >= MIN_RECENT
        ]
        found.sort(key=lambda t: (-t.rise, -t.recent, t.name.casefold(), t.name))
        if kind == "topic":
            report.topics = found[:limit]
        else:
            report.organisations = found[:limit]
    return report


def load(store: ArticleStore) -> list[KBDocument]:
    """Every stored document; :class:`AskError` without a knowledge base."""
    from .ask import NO_KNOWLEDGE_BASE

    try:
        snapshot = store.kb_snapshot()
    except NotImplementedError as exc:
        raise AskError(f"{exc}.") from None
    if not snapshot.citations:
        raise AskError(NO_KNOWLEDGE_BASE)
    texts = store.kb_article_texts([c.link for c in snapshot.citations])
    return documents(snapshot, texts)


def _days(since: timedelta) -> str:
    return f"{since.days} day" + ("" if since.days == 1 else "s")


def render_text(report: TrendReport) -> str:
    """The report as plain text; counts and rises are numbers, never colours (C6)."""
    scope = ""
    if report.about:
        scope += f" about {plain(report.about)}"
    if report.area:
        scope += f" in {report.area}"
    lines = [
        f"Rising{scope}: the last {_days(report.since)} against the {_days(report.since)} "
        f"before ({report.counted} article(s) counted).",
    ]
    if not report.topics and not report.organisations:
        lines += [
            "",
            f"Nothing has risen: no topic or organisation was named by at least "
            f"{MIN_RECENT} articles in the last {_days(report.since)}.",
        ]
        return "\n".join(lines) + "\n"
    for heading, items in (
        ("Topics", report.topics),
        ("Organisations", report.organisations),
    ):
        if not items:
            continue
        lines += ["", heading]
        for n, trend in enumerate(items, 1):
            lines.append(
                f"{n}. {plain(trend.name)} — {trend.recent} article(s), "
                f"{trend.earlier} before ({trend.rise:+d})"
            )
            for document in trend.latest:
                citation = document.citation
                seen = "delivered" if citation.delivered else "read"
                parts = [plain(citation.title) or plain(citation.link)]
                if citation.source:
                    parts.append(plain(citation.source))
                lines.append(
                    f"   - {' — '.join(parts)}, {seen} {plain(citation.delivered_at[:10])}"
                )
                if is_web_link(citation.link):
                    lines.append(f"     {plain(citation.link)}")
    return "\n".join(lines) + "\n"


def as_data(report: TrendReport) -> dict[str, Any]:
    """The report as the MCP ``trends`` tool returns it."""

    def item(trend: Trend) -> dict[str, Any]:
        return {
            "name": plain(trend.name),
            "recent": trend.recent,
            "earlier": trend.earlier,
            "rise": trend.rise,
            "latest": [
                {
                    "title": plain(d.citation.title),
                    "link": plain(d.citation.link)
                    if is_web_link(d.citation.link)
                    else None,
                    "source": plain(d.citation.source) or None,
                    "date": plain(d.citation.delivered_at[:10]),
                    "delivered": d.citation.delivered,
                }
                for d in trend.latest
            ],
        }

    return {
        "since_days": report.since.days,
        "about": report.about,
        "area": report.area,
        "articles_counted": report.counted,
        "topics": [item(t) for t in report.topics],
        "organisations": [item(t) for t in report.organisations],
    }


def report_for(
    config: dict[str, Any],
    since: timedelta,
    about: str | None = None,
    area: str | None = None,
    limit: int = 15,
    now: datetime | None = None,
) -> TrendReport:
    """Open the store, count, close; :class:`AskError` if it cannot."""
    store = open_store(config)
    try:
        docs = load(store)
    finally:
        store.close()
    return trends(docs, now or datetime.now(timezone.utc), since, about, area, limit)


def main(
    since: timedelta,
    about: str | None = None,
    area: str | None = None,
    limit: int = 15,
    config_path: str | None = None,
    verbose: bool = False,
) -> int:
    """Print what is rising; return the exit code (0 or 1)."""
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    try:
        config = load_config(config_path)
    except ConfigError as exc:
        logger.error("%s", exc)
        return 1
    except json.JSONDecodeError as exc:
        logger.error("%s is not valid JSON: %s", config_path or "config.json", exc)
        return 1
    try:
        report = report_for(config, since, about, area, limit)
    except AskError as exc:
        logger.error("%s", exc)
        return 1
    click.echo(render_text(report), nl=False)
    return 0

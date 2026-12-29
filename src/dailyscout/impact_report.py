# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""``dailyscout impact``: what has affected the reader's stakes (ADR-0036).

Read from the store alone: no model is called and nothing is written
(``@AC-coverage-7``). :func:`report_for` gathers, and the rest only shows, so
the command and the MCP server's ``impact`` tool say the same
(``@AC-coverage-10``).
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

import click

from .config import ConfigError, load_config
from .coverage import checked_between
from .kb.ask import AskError, open_store
from .models import Impact, ImpactCheck, NewsArticle
from .safe_text import is_web_link, markdown_link, markdown_text, plain
from .stakes import all_stake_names
from .store.base import ArticleStore

logger = logging.getLogger(__name__)

ALWAYS = datetime.min.replace(tzinfo=timezone.utc)
NO_QUOTE = "No sentence in the articles was found to support this."


@dataclass(frozen=True)
class Event:
    """One impact, and the other reports of the same event, oldest first."""

    impact: Impact
    others: tuple[Impact, ...] = ()


@dataclass
class ImpactReport:
    """What ``dailyscout impact`` shows.

    Attributes:
        start: Since when, as asked for.
        end: Until when.
        stakes: Each stake's name with its events, newest first.
        near_misses: Articles set aside, newest first; ``None`` when they were
            not asked for, in which case ``stakes`` holds the answer.
        checked: The statement of what was checked in the period.
    """

    start: datetime
    end: datetime
    stakes: list[tuple[str, list[Event]]] = field(default_factory=list)
    near_misses: list[ImpactCheck] | None = None
    checked: str = ""


def events(impacts: list[Impact]) -> list[Event]:
    """*impacts* as events, newest first, each with its other reports.

    An event is led by its own impact, which a report from when it was only
    possible may precede. A report whose event is not among *impacts*, because
    that is older, is shown on its own.
    """
    oldest_first = sorted(impacts, key=lambda i: i.found_at or ALWAYS)
    grouped: dict[object, list[Impact]] = {}
    for impact in oldest_first:
        root = impact.repeats if impact.repeats is not None else impact.id
        grouped.setdefault(root if root is not None else id(impact), []).append(impact)
    found = []
    for event, reports in grouped.items():
        lead = next((i for i in reports if i.id == event), reports[0])
        found.append(Event(lead, tuple(i for i in reports if i is not lead)))
    return sorted(found, key=lambda e: e.impact.found_at or ALWAYS, reverse=True)


def report_for(
    config: dict[str, Any],
    since: timedelta,
    stake: str | None = None,
    near_misses: bool = False,
    now: datetime | None = None,
) -> ImpactReport:
    """What affected the stakes, or only *stake*, in the last *since*.

    Raises:
        AskError: The store cannot be read, or *stake* is neither set nor
            recorded; the message names those that are.
    """
    end = now or datetime.now(timezone.utc)
    start = end - since
    store = open_store(config)
    try:
        if not store.supports_impact():
            raise AskError(
                f"{type(store).__name__} cannot keep impacts. Use the sqlite store."
            )
        return _gather(config, store, start, end, stake, near_misses)
    finally:
        store.close()


def _gather(
    config: dict[str, Any],
    store: ArticleStore,
    start: datetime,
    end: datetime,
    stake: str | None,
    near_misses: bool,
) -> ImpactReport:
    # A tick later, so that what was recorded this instant is included.
    until = end + timedelta(microseconds=1)
    named = _names(config, store, until)
    if stake is not None:
        wanted = " ".join(stake.split()).casefold()
        if wanted not in named:
            known = ", ".join(named.values()) or "none"
            raise AskError(f"There is no stake {stake!r}. Set or recorded: {known}.")
        named = {wanted: named[wanted]}

    report = ImpactReport(
        start, end, checked=checked_between(store, start, until, hint=not near_misses)
    )
    if near_misses:
        report.near_misses = [
            check
            for check in store.checks_between(start, until, "aside")
            if any(name.casefold() in named for name in check.stakes)
        ]
        return report
    impacts = store.impacts_between(start, until)
    for key, name in named.items():
        own = [i for i in impacts if i.stake.casefold() == key]
        report.stakes.append((name, events(own)))
    return report


def recorded_stakes(store: ArticleStore) -> list[tuple[str, list[Event]]]:
    """Every stake with a recorded impact, by name, with its events.

    For the knowledge base's pages; empty for a store that keeps no impacts.
    """
    if not store.supports_impact():
        return []
    until = datetime.now(timezone.utc) + timedelta(microseconds=1)
    own: dict[str, list[Impact]] = {}
    names: dict[str, str] = {}
    for impact in store.impacts_between(ALWAYS, until):
        key = impact.stake.casefold()
        names.setdefault(key, impact.stake)  # as last recorded
        own.setdefault(key, []).append(impact)
    return [(names[key], events(own[key])) for key in sorted(own)]


def _names(
    config: dict[str, Any], store: ArticleStore, until: datetime
) -> dict[str, str]:
    """Every stake that can be asked about, by its name ignoring case.

    Those set, ended ones included, in their order; then those once recorded.
    """
    names = {name.casefold(): name for name in all_stake_names(config)}
    recorded = {i.stake for i in store.impacts_between(ALWAYS, until)}
    for check in store.checks_between(ALWAYS, until, "aside"):
        recorded.update(check.stakes)
    for name in sorted(recorded):
        names.setdefault(name.casefold(), name)
    return names


def level(impact: Impact) -> str:
    """The level in words, as messages say it."""
    words = "Direct impact" if impact.level == "direct" else "Possible impact"
    return words if impact.confirmed and impact.quote else f"{words}, unconfirmed"


def _day(moment: datetime | None) -> str:
    return f"{moment:%Y-%m-%d}" if moment else "undated"


def _span(report: ImpactReport) -> str:
    return f"{_day(report.start)} to {_day(report.end)}"


NOTHING = "Nothing recorded in this period."
NO_STAKES = (
    "No stakes are set, and none was ever recorded. List what you have at stake "
    "under `stakes` in your configuration."
)


def render_text(report: ImpactReport) -> str:
    """The report for a terminal, with control characters removed."""
    if report.near_misses is not None:
        lines = [f"Articles that came close to a stake, {_span(report)}"]
        for check in report.near_misses:
            stakes = ", ".join(plain(name) for name in check.stakes)
            lines += ["", f"{_day(check.checked_at)}  {stakes}"]
            lines += _text_article(check.article, check.link, "  ")
            lines.append(f"    Set aside: {plain(check.reason) or 'no reason given'}")
        if not report.near_misses:
            lines += ["", NOTHING]
        return "\n".join([*lines, "", plain(report.checked)]) + "\n"

    if not report.stakes:
        return NO_STAKES + "\n"
    lines = [f"What affected your stakes, {_span(report)}"]
    for name, found in report.stakes:
        lines += ["", plain(name)]
        if not found:
            lines.append(f"  {NOTHING}")
        for event in found:
            impact = event.impact
            lines += [
                f"  {_day(impact.found_at)}  {level(impact)}: {plain(impact.effect)}",
                f"    {_quote(impact)}",
            ]
            for article in impact.articles:
                lines += _text_article(article, article.link, "    ")
            for later in event.others:
                lines.append(f"    Also reported on {_day(later.found_at)}:")
                for article in later.articles:
                    lines += _text_article(article, article.link, "      ")
    return "\n".join([*lines, "", plain(report.checked)]) + "\n"


def _quote(impact: Impact) -> str:
    if impact.confirmed and impact.quote:
        return f"“{plain(impact.quote)}”"
    return NO_QUOTE


def _text_article(article: NewsArticle | None, link: str, indent: str) -> list[str]:
    title = plain(article.title) if article else ""
    source = plain(article.source) if article else ""
    lines = [f"{indent}- {title or 'Untitled'}{f' ({source})' if source else ''}"]
    if is_web_link(link):
        lines.append(f"{indent}  {plain(link)}")
    return lines


def render_markdown(report: ImpactReport) -> str:
    """The report as Markdown to keep, every text escaped (ADR-0019)."""
    if report.near_misses is not None:
        lines = [f"# Articles that came close to a stake, {_span(report)}"]
        for check in report.near_misses:
            stakes = ", ".join(markdown_text(plain(name)) for name in check.stakes)
            reason = markdown_text(plain(check.reason)) or "no reason given"
            lines += [
                "",
                f"- {_day(check.checked_at)}, {stakes}: "
                f"{markdown_article(check.article, check.link)}  ",
                f"  Set aside: {reason}",
            ]
        if not report.near_misses:
            lines += ["", NOTHING]
        return "\n".join([*lines, "", markdown_text(plain(report.checked))]) + "\n"

    if not report.stakes:
        return NO_STAKES + "\n"
    lines = [f"# What affected your stakes, {_span(report)}"]
    for name, found in report.stakes:
        lines += ["", f"## {markdown_text(plain(name))}", ""]
        lines += markdown_events(found) or [NOTHING]
    return "\n".join([*lines, "", markdown_text(plain(report.checked))]) + "\n"


def markdown_events(found: list[Event]) -> list[str]:
    """Each event as a list item, with its quote and its articles."""
    lines = []
    for event in found:
        impact = event.impact
        lines += [
            f"- **{_day(impact.found_at)}, {level(impact)}:** "
            f"{markdown_text(plain(impact.effect))}  ",
            f"  {markdown_text(_quote(impact))}",
        ]
        lines += [f"    - {markdown_article(a, a.link)}" for a in impact.articles]
        for later in event.others:
            lines += [
                f"    - {markdown_article(a, a.link)}, also reported on "
                f"{_day(later.found_at)}"
                for a in later.articles
            ]
    return lines


def markdown_article(article: NewsArticle | None, link: str) -> str:
    """An article's title, linked when that is safe, and its source."""
    title = markdown_text(plain(article.title)) if article else ""
    title = title or "Untitled"
    if is_web_link(link):
        title = f"[{title}]({markdown_link(link)})"
    source = markdown_text(plain(article.source)) if article else ""
    return f"{title} ({source})" if source else title


def as_data(report: ImpactReport) -> dict[str, Any]:
    """The report as data, for the MCP server's ``impact`` tool.

    Every text on one line without control characters, and only ``http(s)``
    links. Of a stake, its name alone.
    """
    return {
        "since": _day(report.start),
        "until": _day(report.end),
        "stakes": [
            {"stake": plain(name), "impacts": [_event_data(e) for e in found]}
            for name, found in report.stakes
        ],
        "near_misses": None
        if report.near_misses is None
        else [
            {
                "date": _day(check.checked_at),
                "stakes": [plain(name) for name in check.stakes],
                "article": _article_data(check.article, check.link),
                "reason": plain(check.reason) or None,
            }
            for check in report.near_misses
        ],
        "checked": plain(report.checked),
    }


def _event_data(event: Event) -> dict[str, Any]:
    impact = event.impact
    confirmed = bool(impact.confirmed and impact.quote)
    return {
        "date": _day(impact.found_at),
        "level": impact.level,
        "confirmed": confirmed,
        "effect": plain(impact.effect),
        "quote": plain(impact.quote) if confirmed else None,
        "articles": [_article_data(a, a.link) for a in impact.articles],
        "other_reports": [
            {
                "date": _day(later.found_at),
                "articles": [_article_data(a, a.link) for a in later.articles],
            }
            for later in event.others
        ],
    }


def _article_data(article: NewsArticle | None, link: str) -> dict[str, Any]:
    return {
        "title": (plain(article.title) if article else "") or "Untitled",
        "source": (plain(article.source) if article else "") or None,
        "link": plain(link) if is_web_link(link) else None,
    }


def main(
    since: timedelta,
    stake: str | None = None,
    near_misses: bool = False,
    output: str = "text",
    config_path: str | None = None,
) -> int:
    """Print the report; return the exit code (0 or 1)."""
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    try:
        config = load_config(config_path)
    except ConfigError as exc:
        logger.error("%s", exc)
        return 1
    except json.JSONDecodeError as exc:
        logger.error("%s is not valid JSON: %s", config_path or "config.json", exc)
        return 1
    try:
        report = report_for(config, since, stake, near_misses)
    except AskError as exc:
        logger.error("%s", exc)
        return 1
    render = render_markdown if output == "markdown" else render_text
    click.echo(render(report), nl=False)
    return 0

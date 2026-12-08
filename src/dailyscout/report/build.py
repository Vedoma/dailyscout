# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Assemble a period report from stored history (TASK-017).

Reads a window out of the article store and returns what the renderer needs.
This is the caller `delivered_between` was specified for in ADR-0011 — the read
path was settled when the store was built precisely so this milestone would not
reshape it.

Strictly a **read**.  Producing a report leaves stored history byte-identical:
if reporting marked articles, asking a question would change the answer to the
next one, and a digest run afterwards would deliver something different because
a report had been produced (``@AC-report-4``).

Nothing is fetched.  No source adapter is constructed and no feed is contacted
(``@AC-report-2``) — re-fetching would also give a different answer each time a
feed rotates its window, which would defeat reproducibility.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from ..models import NewsArticle
from ..plugins import create_store
from .render import ReportPeriod

_PERIOD_PATTERN = re.compile(r"^\s*(\d+)\s*([dwm])\s*$", re.IGNORECASE)

_PERIOD_UNITS = {
    "d": 1,
    "w": 7,
    "m": 30,  # A calendar month is ambiguous; 30 days is stated rather than guessed.
}


class InvalidPeriodError(ValueError):
    """Raised when a period string cannot be understood."""


def parse_period(period: str) -> timedelta:
    """Parse a period such as ``"30d"``, ``"2w"`` or ``"3m"``.

    Raises:
        InvalidPeriodError: If the period is not understood.  The message shows
            the accepted forms rather than only rejecting the input.
    """
    match = _PERIOD_PATTERN.match(period or "")
    if not match:
        raise InvalidPeriodError(
            f"Cannot understand the period {period!r}. "
            f"Use a number followed by d, w or m — for example 7d, 2w or 3m."
        )
    amount = int(match.group(1))
    if amount < 1:
        raise InvalidPeriodError(f"The period must be at least 1; got {amount}.")
    return timedelta(days=amount * _PERIOD_UNITS[match.group(2).lower()])


def build_report(
    config: dict[str, Any],
    since: timedelta,
    now: datetime | None = None,
) -> tuple[list[NewsArticle], ReportPeriod, list[NewsArticle]]:
    """Return the articles delivered in the window, the window, and the rest.

    The rest are the articles collected in the window by a weekly or monthly
    schedule but never delivered (ADR-0025), one per link, so a report covers
    everything collected and not only what a digest held. A store without
    collection has none.

    Args:
        config: Pipeline configuration.
        since: How far back to report.
        now: End of the window.  Injectable so a caller — and a test — can fix
            it; the report is reproducible only if the window is an input
            rather than something read from the clock mid-render.

    Returns:
        The delivered articles in the store's ordering, the period they cover,
        and the collected articles not delivered, in the store's ordering.

    Raises:
        StoreError: If the store cannot be opened or read.  Deliberately not
            caught here: an unreadable store must fail loudly rather than
            produce an empty report indistinguishable from a quiet period.
    """
    end = now or datetime.now(timezone.utc)
    requested_start = end - since

    # A window reaching past retention is *reported*, never silently clamped.
    # A silent clamp would make a 180-day report against 90-day retention
    # understate the period and read as though the sector went quiet
    # (@AC-report-9).
    retention_days = config.get("retention_days", 365)
    retention_start = end - timedelta(days=retention_days)
    truncated = requested_start < retention_start
    start = retention_start if truncated else requested_start

    store = create_store(config)
    store.open(config)
    try:
        articles = store.delivered_between(start, end)
        collected = (
            store.collected_between(start, end) if store.supports_collection() else []
        )
    finally:
        store.close()

    seen = {article.link for article in articles}
    undelivered: list[NewsArticle] = []
    for article in collected:
        if article.link not in seen:
            seen.add(article.link)
            undelivered.append(article)

    period = ReportPeriod(start=start, end=end, truncated_by_retention=truncated)
    return articles, period, undelivered

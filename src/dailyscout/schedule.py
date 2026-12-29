# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""When a scheduled delivery is due (ADR-0025).

Pure arithmetic: the schedule comes from the configuration and the clock and
the last delivery are arguments, so every rule here is testable without a
store or a sleeping test.

A delivery is due at 00:00 UTC of the scheduled day, or at ``delivery_hour``
of every day on the ``once-daily`` schedule (ADR-0035). Daily Scout is started
by the reader's scheduler and may miss a run, so "due" never means "today is
the day": it means a boundary has passed since the last delivery. A run a day
late is therefore still due, and because the next boundary is computed from
the calendar, the schedule does not drift (``@AC-schedule-4``).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from .config_schema import WEEKDAYS


def schedule_of(config: dict[str, Any]) -> str:
    """The configured schedule, ``daily`` when none is set."""
    schedule: str = config.get("delivery_schedule", "daily")
    return schedule


def is_scheduled(config: dict[str, Any]) -> bool:
    """Whether runs collect, and deliver only when due: all but ``daily``."""
    return schedule_of(config) != "daily"


def _midnight(day: datetime) -> datetime:
    return day.astimezone(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )


def _month_day(year: int, month: int, day: int) -> datetime:
    return datetime(year, month, day, tzinfo=timezone.utc)


def latest_boundary(config: dict[str, Any], now: datetime) -> datetime:
    """The latest scheduled delivery time at or before *now*.

    For a daily schedule, that is the start of *now*'s day.
    """
    today = _midnight(now)
    schedule = schedule_of(config)
    if schedule == "weekly":
        weekday = WEEKDAYS.index(config.get("delivery_weekday", "monday"))
        return today - timedelta(days=(today.weekday() - weekday) % 7)
    if schedule == "monthly":
        day: int = config.get("delivery_day", 1)
        if today.day >= day:
            return _month_day(today.year, today.month, day)
        year, month = (
            (today.year, today.month - 1)
            if today.month > 1
            else (
                today.year - 1,
                12,
            )
        )
        return _month_day(year, month, day)
    if schedule == "once-daily":
        due = today + timedelta(hours=config.get("delivery_hour", 0))
        return due if due <= now else due - timedelta(days=1)
    return today


def next_boundary(config: dict[str, Any], now: datetime) -> datetime:
    """The first scheduled delivery time after *now*."""
    latest = latest_boundary(config, now)
    schedule = schedule_of(config)
    if schedule == "weekly":
        return latest + timedelta(days=7)
    if schedule == "monthly":
        year, month = (
            (latest.year, latest.month + 1)
            if latest.month < 12
            else (latest.year + 1, 1)
        )
        return _month_day(year, month, latest.day)
    return latest + timedelta(days=1)


def is_due(
    config: dict[str, Any], last_delivery: datetime | None, now: datetime
) -> bool:
    """Whether a run at *now* must deliver, given the last delivery's time.

    Due when there has never been a delivery, so that a new configuration is
    seen to work at once, or when the last delivery is older than the latest
    boundary.
    """
    if last_delivery is None:
        return True
    return last_delivery < latest_boundary(config, now)


def due_time(config: dict[str, Any], boundary: datetime) -> str:
    """When *boundary* is, for a reader: with its hour if the schedule has one."""
    if schedule_of(config) == "once-daily":
        return f"{boundary:%Y-%m-%d} at {boundary:%H:%M} UTC"
    return f"{boundary:%Y-%m-%d}"


def daily_title(day: date) -> str:
    """The heading of a daily digest delivered on *day*.

    For example ``Daily Scout digest — 10 December 2026``. It names Daily Scout
    and the day rather than a topic, since the reader's profile sets the field.
    """
    return f"Daily Scout digest — {day.day} {day:%B %Y}"


def alert_title(day: date) -> str:
    """The heading of an alert sent on *day* (ADR-0035)."""
    return f"Daily Scout alert — {day.day} {day:%B %Y}"


def period_title(config: dict[str, Any], start: date, end: date) -> str:
    """The heading of a scheduled delivery covering *start* to *end*.

    For example ``Daily Scout weekly digest — 24 November – 1 December 2026``;
    a period within one day names that day alone. A once-daily digest is titled
    like a daily one, unless missed runs made it cover more than a day.
    """
    name = f"Daily Scout {schedule_of(config)} digest"
    if schedule_of(config) == "once-daily":
        if end - start <= timedelta(days=1):
            return daily_title(end)
        name = "Daily Scout digest"
    if start >= end:
        return f"{name} — {end.day} {end:%B %Y}"
    if start.year != end.year:
        span = f"{start.day} {start:%B %Y} – {end.day} {end:%B %Y}"
    elif start.month != end.month:
        span = f"{start.day} {start:%B} – {end.day} {end:%B %Y}"
    else:
        span = f"{start.day}–{end.day} {end:%B %Y}"
    return f"{name} — {span}"

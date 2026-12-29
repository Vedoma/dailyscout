# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Resolve what the reader has at stake from configuration (ADR-0034, TASK-111).

A stake is a project, a plan or a commitment the reader declares, so an article
can be judged by what it means for that and not only by how interesting it is.
Its rules are in :func:`dailyscout.config_schema.validate_stakes`; this module
turns a valid configuration into :class:`~dailyscout.models.Stake` values.

Like :mod:`.profile`, resolution is pure: it returns what a caller should log.
Only a stake's name is ever put in a message. The rest describes private plans.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from .models import Stake


def _clean(text: str) -> str:
    """*text* on one line, so no field can break a prompt's or message's layout."""
    return " ".join(text.split())


def all_stake_names(config: dict[str, Any]) -> list[str]:
    """The names of all stakes set, ended ones included, in their order."""
    return [_clean(entry["name"]) for entry in config.get("stakes") or []]


def stake_names(config: dict[str, Any]) -> set[str]:
    """The names of all stakes set, ended ones included, for comparing."""
    return {name.casefold() for name in all_stake_names(config)}


def resolve_stakes(
    config: dict[str, Any], today: date | None = None
) -> tuple[list[Stake], list[str]]:
    """Return the stakes watched today, in order, and what to say of the others.

    ``today`` is the UTC date unless given. A stake is watched up to and
    including its ``until`` date; each one past it gives one message.
    """
    today = today or datetime.now(timezone.utc).date()
    watched: list[Stake] = []
    ended: list[str] = []
    for entry in config.get("stakes") or []:
        stake = Stake(
            name=_clean(entry["name"]),
            about=_clean(entry["about"]),
            depends_on=tuple(_clean(i) for i in entry.get("depends_on") or []),
            changes_if=tuple(_clean(i) for i in entry.get("changes_if") or []),
            until=date.fromisoformat(entry["until"]) if entry.get("until") else None,
        )
        if stake.until is not None and stake.until < today:
            ended.append(
                f"The stake {stake.name!r} ended on {stake.until.isoformat()} and is "
                "no longer watched. Remove it, or change its 'until' date."
            )
        else:
            watched.append(stake)
    return watched, ended

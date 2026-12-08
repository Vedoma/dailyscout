# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Resolve the reader profile from configuration (ADR-0013, TASK-021).

A configuration describes its reader with ``profile``. Configurations written
before ``profile`` existed use ``user_context`` — three free-text strings — and
must keep working, so they are mapped onto an equivalent profile.

Resolution is **pure**: it returns the profile and the warnings a caller should
show, and logs nothing itself. The prompt builders resolve the profile once for
filtering and again for summarising; if resolution logged, every deprecation
warning would print twice per run. The pipeline emits the warnings once.
"""

from __future__ import annotations

from typing import Any

Profile = dict[str, Any]

_STRING_FIELDS = ("role", "sector", "region")
_LIST_FIELDS = ("interests", "ignore", "watch")


def _clean(profile: dict[str, Any]) -> Profile:
    """Drop empty fields, so a profile of blanks is treated as absent."""
    cleaned: Profile = {}
    for key in _STRING_FIELDS:
        value = profile.get(key)
        if isinstance(value, str) and value.strip():
            cleaned[key] = value.strip()
    for key in _LIST_FIELDS:
        items = [
            i.strip()
            for i in profile.get(key) or []
            if isinstance(i, str) and i.strip()
        ]
        if items:
            cleaned[key] = items
    return cleaned


def _from_user_context(ctx: dict[str, Any]) -> Profile:
    """Map the legacy ``user_context`` onto a profile.

    ``industry`` becomes ``sector``, ``region`` stays ``region``, and ``focus`` —
    a comma-separated string — becomes the ``interests`` list.
    """
    focus = ctx.get("focus")
    interests = (
        [part.strip() for part in focus.split(",") if part.strip()]
        if isinstance(focus, str)
        else []
    )
    return _clean(
        {
            "sector": ctx.get("industry"),
            "region": ctx.get("region"),
            "interests": interests,
        }
    )


def resolve_profile(config: dict[str, Any]) -> tuple[Profile | None, list[str]]:
    """Return the reader profile and any warnings about how it was resolved.

    Returns:
        ``(profile, warnings)``. ``profile`` is ``None`` when the configuration
        describes no reader, in which case articles are judged for general
        interest.
    """
    warnings: list[str] = []
    profile = _clean(config.get("profile") or {})
    legacy = config.get("user_context") or {}

    if profile:
        if legacy:
            warnings.append(
                "Both 'profile' and the deprecated 'user_context' are set; "
                "'user_context' is ignored. Remove it from your configuration."
            )
        return profile, warnings

    if legacy:
        mapped = _from_user_context(legacy)
        warnings.append(
            "'user_context' is deprecated; describe the reader with 'profile' instead "
            "(role, sector, region, interests, ignore, watch). It still works for now."
        )
        return (mapped or None), warnings

    return None, warnings

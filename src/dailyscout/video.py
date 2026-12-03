# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Watching relevant YouTube videos with a Gemini model (ADR-0027).

Off by default. When ``youtube_video_analysis`` is on, the videos that pass
scoring, at most ``youtube_max_videos_per_run`` of them, are described by
``youtube_video_model``, and the description becomes their text.
"""

from __future__ import annotations

import importlib.util
from typing import Any

#: The module the ``gemini`` extra provides.
GEMINI_MODULE = "google.genai"

MISSING_EXTRA = (
    "youtube_video_analysis: needs the optional Gemini SDK, since videos are "
    'watched by a Gemini model. Install it with: pip install "dailyscout[gemini]" '
    "(in a source checkout: uv sync --extra gemini), or set youtube_video_analysis "
    "to false"
)


def analysis_on(config: dict[str, Any]) -> bool:
    """Whether relevant videos are to be watched."""
    return config.get("youtube_video_analysis") is True


def missing_extra(config: dict[str, Any]) -> str | None:
    """The problem to report when analysis is on but the Gemini SDK is absent."""
    if not analysis_on(config):
        return None
    try:
        found = importlib.util.find_spec(GEMINI_MODULE) is not None
    except ModuleNotFoundError:
        found = False
    return None if found else MISSING_EXTRA

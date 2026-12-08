# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Watching relevant YouTube videos with a Gemini model (ADR-0027).

Off by default. When ``youtube_video_analysis`` is on, the videos that pass
scoring, at most ``youtube_max_videos_per_run`` of them, are described by
``youtube_video_model``, and the description becomes their text.
"""

from __future__ import annotations

import importlib.util
import logging
from typing import Any
from urllib.parse import urlsplit

from .models import NewsArticle

logger = logging.getLogger(__name__)

#: The registry name of the adapter that watches videos.
VIDEO_PROVIDER = "gemini"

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


#: Hosts whose /watch and /shorts/ pages are YouTube videos.
YOUTUBE_HOSTS = frozenset({"youtube.com", "www.youtube.com", "m.youtube.com"})


def is_youtube_video(url: str) -> bool:
    """Whether *url* is a YouTube video: a ``/watch``, ``/shorts/`` or youtu.be link."""
    parts = urlsplit(url or "")
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https"):
        return False
    if host == "youtu.be":
        return len(parts.path) > 1
    return host in YOUTUBE_HOSTS and (
        parts.path == "/watch" or parts.path.startswith("/shorts/")
    )


def create_video_llm(config: dict[str, Any]) -> Any:
    """The adapter that watches videos, or ``None`` with analysis off.

    Always the Gemini registry entry, whatever ``llm_provider`` is: only
    Gemini watches a video by its address (ADR-0027).

    Raises:
        MissingCredentialError: If ``GOOGLE_API_KEY`` is not set.
        ImportError: If the ``gemini`` extra is not installed.
    """
    if not analysis_on(config):
        return None
    from .plugins import LLM_REGISTRY

    return LLM_REGISTRY.get(VIDEO_PROVIDER).from_env()


def watch_videos(
    articles: list[NewsArticle], config: dict[str, Any], watcher: Any
) -> None:
    """Describe the best-scored videos among *articles*, in place.

    At most ``youtube_max_videos_per_run``, highest score first, ties in the
    given order (``@AC-pub-6``). A video's account becomes its ``text``; a
    failed or empty one leaves the video on its description (``@AC-pub-7``).
    """
    if watcher is None:
        return
    bound: int = config.get("youtube_max_videos_per_run", 3)
    videos = [a for a in articles if is_youtube_video(a.link)]
    chosen = sorted(videos, key=lambda a: -(a.relevance_score or 0))[:bound]
    watched = 0
    for video in chosen:
        try:
            text = watcher.describe_video(video.link, config)
        except Exception as exc:  # noqa: BLE001 - one video must not cost the run
            logger.info("Video not watched, %s: %s", video.link, exc)
            continue
        if text:
            video.text = text
            watched += 1
        else:
            logger.info("Video not watched, %s: the model gave no account", video.link)
    if videos:
        logger.info(
            "Videos: watched %d of %d relevant (at most %d per run)",
            watched,
            len(videos),
            bound,
        )

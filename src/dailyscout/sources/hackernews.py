# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Hacker News source adapter (ADR-0014).

Selects popular recent stories with one request to the Algolia HN Search
API, which filters by creation time and points on the server.
"""

import logging
import time
from typing import Any

import requests

from .. import __version__
from ..helpers import error_name, run_with_deadline, strip_html
from ..models import NewsArticle, SourceCheck
from .base import SourceAdapter

logger = logging.getLogger(__name__)

API_URL = "https://hn.algolia.com/api/v1/search"
DISCUSSION_URL = "https://news.ycombinator.com/item?id={id}"

#: Longest a single connect or read on the API's socket may block (NFR-001).
SOCKET_TIMEOUT_SECONDS = 10

#: Longest the request may take in total, as for a feed download.
DEADLINE_SECONDS = 30

#: What a reader knows this source by.
NAME = "Hacker News"

#: Every article from this source carries this region; stories are not regional.
REGION = "Global"

#: Like an RSS description, what the model sees is capped.
DESCRIPTION_LIMIT = 500


class HackerNewsSource(SourceAdapter):
    """Fetch popular recent Hacker News stories.

    Reads ``hours_back``, ``hn_min_points`` and ``hn_max_stories`` from the
    configuration. Needs no credentials.
    """

    def __init__(self) -> None:
        self._check: SourceCheck | None = None

    def checks(self) -> list[SourceCheck]:
        """One, for the search; no story over the threshold is an answer too."""
        return [self._check] if self._check else []

    def fetch(self, config: dict[str, Any]) -> list[NewsArticle]:
        """Fetch stories posted within the window that reached the threshold.

        Args:
            config: Pipeline configuration dictionary.

        Returns:
            Articles ordered by points, highest first, at most
            ``hn_max_stories`` of them. Empty when Hacker News could not be
            fetched; the failure is logged at ERROR.
        """
        hours_back: int = config.get("hours_back", 24)
        min_points: int = config.get("hn_min_points", 100)
        max_stories: int = config.get("hn_max_stories", 30)
        since = int(time.time()) - hours_back * 3600
        try:
            hits = run_with_deadline(
                lambda: _search(since, min_points, max_stories),
                DEADLINE_SECONDS,
                "hackernews",
            )
            articles = _to_articles(hits, max_stories)
        except Exception as exc:
            logger.error("Could not fetch Hacker News: %s", exc)
            self._check = SourceCheck(NAME, False, problem=error_name(exc))
            return []
        self._check = SourceCheck(NAME, True, len(articles))
        logger.info("Fetched %d stories from Hacker News", len(articles))
        return articles


def _search(since: int, min_points: int, max_stories: int) -> list[dict[str, Any]]:
    """Ask the API for stories created after *since* with *min_points* or more.

    Raises:
        requests.RequestException: The request failed, a socket operation
            timed out, or the API answered with an HTTP error status.
        ValueError: The response was not the expected JSON shape.
    """
    params: dict[str, str | int] = {
        "tags": "story",
        "numericFilters": f"created_at_i>{since},points>={min_points}",
        "hitsPerPage": max_stories,
    }
    response = requests.get(
        API_URL,
        params=params,
        timeout=SOCKET_TIMEOUT_SECONDS,
        headers={"User-Agent": f"dailyscout/{__version__}"},
    )
    response.raise_for_status()
    hits = response.json().get("hits")
    if not isinstance(hits, list):
        raise ValueError("response has no list of hits")
    return hits


def _to_articles(hits: list[dict[str, Any]], max_stories: int) -> list[NewsArticle]:
    """Map API hits to articles: highest points first, one per link, capped."""
    ordered = sorted(hits, key=lambda h: h.get("points") or 0, reverse=True)
    articles: list[NewsArticle] = []
    seen: set[str] = set()
    for hit in ordered:
        link = hit.get("url") or DISCUSSION_URL.format(id=hit["objectID"])
        if link in seen:
            continue
        seen.add(link)
        articles.append(
            NewsArticle(
                title=hit.get("title") or "",
                link=link,
                description=_describe(hit),
                published=hit.get("created_at") or "Unknown",
                source=NAME,
                region=REGION,
            )
        )
        if len(articles) == max_stories:
            break
    return articles


def _describe(hit: dict[str, Any]) -> str:
    """What the model sees: the story's reception, then a text post's text."""
    points = hit.get("points") or 0
    comments = hit.get("num_comments") or 0
    text = f"{points} points and {comments} comments on Hacker News."
    if hit.get("story_text"):
        text += " " + strip_html(hit["story_text"]).strip()
    return text[:DESCRIPTION_LIMIT]

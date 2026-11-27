# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""RSS source adapter.

Fetches articles from a collection of RSS/Atom feeds grouped by
geographic region, using the ``feedparser`` library.
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import feedparser

from ..config import load_feed_sources
from ..helpers import strip_html
from ..models import NewsArticle
from .base import SourceAdapter

logger = logging.getLogger(__name__)


class RSSSource(SourceAdapter):
    """Fetch articles from a collection of RSS feeds defined in a JSON file.

    Feed sources are loaded from a JSON file (default: the ``default.json``
    bundled with the package)
    that maps region names to lists of feed descriptors.
    """

    def __init__(self, feed_path: str | None = None) -> None:
        """Initialize the RSS source.

        Args:
            feed_path: Path to the feed sources JSON file.  When ``None``,
                defaults to the feed file bundled with the package.
        """
        self._feed_path = feed_path

    def fetch(self, config: dict[str, Any]) -> list[NewsArticle]:
        """Fetch articles from all configured RSS feeds.

        De-duplicates by URL and normalised title.  Skips articles older
        than ``config["hours_back"]`` hours.

        Args:
            config: Pipeline configuration dictionary.  ``config["feed_path"]``
                selects a custom feed file when the adapter was constructed
                without an explicit one.

        Returns:
            De-duplicated list of recent articles across all feeds and regions.
        """
        hours_back: int = config.get("hours_back", 24)
        entries_per_feed: int = config.get("entries_per_feed", 20)

        # An explicit constructor argument wins, so programmatic callers and
        # tests keep full control; otherwise the config key decides, and
        # failing that the feed file bundled with the package is used.
        feed_path = self._feed_path or config.get("feed_path")
        sources = load_feed_sources(feed_path)
        return _fetch_articles(sources, hours_back, entries_per_feed)


def _parse_feed(url: str) -> Any:
    """Retrieve and parse one feed.

    The single point where a feed is fetched, so the network behaviour of a
    run is decided here and tests can stand in for it.

    Args:
        url: The feed URL.

    Returns:
        The parsed feed, as returned by :func:`feedparser.parse`.
    """
    return feedparser.parse(url)


def _fetch_articles(
    sources: dict[str, list[dict]],
    hours_back: int,
    entries_per_feed: int,
) -> list[NewsArticle]:
    """Fetch and de-duplicate articles across all feeds.

    Args:
        sources: Region-to-feeds mapping from
            :func:`~dailyscout.config.load_feed_sources`.
        hours_back: Only include articles published within this many hours.
        entries_per_feed: Maximum entries to read from each feed.

    Returns:
        De-duplicated list of :class:`~dailyscout.models.NewsArticle` instances.
    """
    articles: list[NewsArticle] = []
    cutoff_time = datetime.now(timezone.utc) - timedelta(hours=hours_back)
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()

    for region, feeds in sources.items():
        logger.info("Fetching from %s sources…", region)

        for feed_config in feeds:
            try:
                logger.info("  - %s", feed_config["name"])
                feed = _parse_feed(feed_config["url"])

                for entry in feed.entries[:entries_per_feed]:
                    pub_date = None
                    if hasattr(entry, "published_parsed") and entry.published_parsed:
                        year, month, day, hour, minute, second = entry.published_parsed[
                            :6
                        ]
                        pub_date = datetime(
                            year, month, day, hour, minute, second, tzinfo=timezone.utc
                        )

                    if pub_date and pub_date < cutoff_time:
                        continue

                    link = entry.get("link", "")
                    if link in seen_urls:
                        continue
                    seen_urls.add(link)

                    title = getattr(entry, "title", "")
                    norm_title = title.lower().strip()
                    if norm_title and norm_title in seen_titles:
                        continue
                    seen_titles.add(norm_title)

                    raw_desc = entry.get("summary", entry.get("description", ""))
                    articles.append(
                        NewsArticle(
                            title=title,
                            link=link,
                            description=strip_html(raw_desc)[:500],
                            published=entry.get("published", "Unknown"),
                            source=feed_config["name"],
                            region=region,
                        )
                    )

            except Exception as e:
                logger.warning("Error fetching %s: %s", feed_config["name"], e)

    logger.info("Total articles fetched: %d", len(articles))
    return articles

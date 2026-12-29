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
import requests

from ..config import load_feed_sources
from ..helpers import error_name, html_to_text, run_with_deadline, strip_html
from ..models import NewsArticle, SourceCheck
from .base import SourceAdapter

logger = logging.getLogger(__name__)

#: Longest a single connect or read on a feed's socket may block.
SOCKET_TIMEOUT_SECONDS = 10

#: Longest one feed's retrieval may take in total. The socket timeout alone
#: would not bound it: a server sending a byte every few seconds never trips a
#: per-read timeout, and name resolution is not covered by it at all.
FEED_DEADLINE_SECONDS = 30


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
        self._checks: list[SourceCheck] = []

    def checks(self) -> list[SourceCheck]:
        """One per feed: answered when what came back held an entry, new or not."""
        return list(self._checks)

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
        text_limit: int = config.get("article_text_max_chars", 4000)

        # An explicit constructor argument wins, so programmatic callers and
        # tests keep full control; otherwise the config key decides, and
        # failing that the feed file bundled with the package is used.
        feed_path = self._feed_path or config.get("feed_path")
        sources = load_feed_sources(feed_path, config.get("feed_collections"))
        self._checks = []
        return _fetch_articles(
            sources, hours_back, entries_per_feed, text_limit, self._checks
        )


def _parse_feed(url: str) -> Any:
    """Retrieve one feed within a deadline and parse it.

    feedparser fetches URLs itself but accepts no timeout, so one
    unresponsive feed could hang a run indefinitely. The feed is downloaded
    on a worker thread instead, and abandoned if it has not arrived within
    ``FEED_DEADLINE_SECONDS``. The thread is a daemon, so an abandoned
    download can neither block the run nor keep the process alive.

    Args:
        url: The feed URL.

    Returns:
        The parsed feed, as returned by :func:`feedparser.parse`.

    Raises:
        TimeoutError: The feed did not arrive within the deadline.
        requests.RequestException: The feed could not be retrieved, a single
            socket operation timed out, or the server answered with an HTTP
            error.
    """
    content, headers = run_with_deadline(
        lambda: _download(url), FEED_DEADLINE_SECONDS, f"feed {url}"
    )
    return feedparser.parse(content, response_headers=headers)


def _download(url: str) -> tuple[bytes, dict[str, str]]:
    """Fetch a feed's bytes, with every socket operation under a timeout.

    Args:
        url: The feed URL.

    Returns:
        The body, and the response headers feedparser uses to detect the
        encoding and resolve relative links.
    """
    response = requests.get(
        url,
        timeout=SOCKET_TIMEOUT_SECONDS,
        headers={"User-Agent": feedparser.USER_AGENT},
    )
    response.raise_for_status()
    headers = {
        "content-type": response.headers.get("Content-Type", ""),
        "content-location": response.url,
    }
    return response.content, headers


def _entry_text(entry: Any, limit: int) -> str | None:
    """The entry's own content as plain text, capped; ``None`` without any.

    ``content:encoded`` (RSS) and Atom ``content`` both arrive as
    ``entry.content``, a list of parts; a Substack post or a full-text blog
    carries the whole post there (ADR-0027).
    """
    parts = entry.get("content") or []
    text = "\n\n".join(
        html_to_text(part.get("value", "")) for part in parts if part.get("value")
    ).strip()
    return text[:limit] if text else None


def _fetch_articles(
    sources: dict[str, list[dict]],
    hours_back: int,
    entries_per_feed: int,
    text_limit: int = 4000,
    checks: list[SourceCheck] | None = None,
) -> list[NewsArticle]:
    """Fetch and de-duplicate articles across all feeds.

    Args:
        sources: Region-to-feeds mapping from
            :func:`~dailyscout.config.load_feed_sources`.
        hours_back: Only include articles published within this many hours.
        entries_per_feed: Maximum entries to read from each feed.
        text_limit: Longest text kept from an entry's own content
            (``article_text_max_chars``).
        checks: Gains one entry per feed, saying whether it answered (ADR-0036).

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
            before = len(articles)
            problem = ""
            try:
                logger.info("  - %s", feed_config["name"])
                feed = _parse_feed(feed_config["url"])
                if not feed.entries:
                    # A page that is not a feed parses without an error.
                    problem = "no entries; it may no longer be a feed"
                    logger.warning("%s: %s", feed_config["name"], problem)

                for entry in feed.entries[:entries_per_feed]:
                    pub_date = None
                    # An item dated only by Atom <updated> or RSS 1.0 dc:date has
                    # no publication time; its update time dates it instead, so
                    # hours_back applies to it too.
                    parsed = entry.get("published_parsed") or entry.get(
                        "updated_parsed"
                    )
                    if parsed:
                        year, month, day, hour, minute, second = parsed[:6]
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
                            published=entry.get("published")
                            or entry.get("updated")
                            or "Unknown",
                            source=feed_config["name"],
                            region=region,
                            text=_entry_text(entry, text_limit),
                        )
                    )

            except Exception as e:
                problem = error_name(e)
                logger.warning("Error fetching %s: %s", feed_config["name"], e)

            if checks is not None:
                found = len(articles) - before
                checks.append(
                    SourceCheck(feed_config["name"], not problem, found, problem)
                )

    logger.info("Total articles fetched: %d", len(articles))
    return articles

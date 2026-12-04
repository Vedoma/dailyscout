# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""``dailyscout discover URL``: find a page's feeds (ADR-0027).

Substack publications, YouTube channels and most blogs publish a feed and
announce it in their pages' ``<link rel="alternate">`` tags. This reads the
page once and prints the feed entries to add to the feed file, as JSON, so a
reader or their agent never has to read the HTML. Nothing is written.
"""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlsplit

import feedparser
import requests

from . import __version__
from .helpers import run_with_deadline

#: As for feeds and article pages (NFR-001).
SOCKET_TIMEOUT_SECONDS = 10
PAGE_DEADLINE_SECONDS = 30
MAX_PAGE_BYTES = 2 * 1024 * 1024

FEED_TYPES = ("application/rss+xml", "application/atom+xml")

_YOUTUBE_CHANNEL = re.compile(r"^/channel/(UC[A-Za-z0-9_-]{22})/?")
_YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com"}

YOUTUBE_FEED = "https://www.youtube.com/feeds/videos.xml?channel_id={channel}"


class DiscoverError(RuntimeError):
    """No feed could be found; the message says why, in one line."""


class _FeedLinks(HTMLParser):
    """Collect ``<link rel="alternate">`` feeds and the page's title."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.feeds: list[tuple[str, str]] = []
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name.lower(): (value or "") for name, value in attrs}
        if tag == "link":
            rel = values.get("rel", "").lower().split()
            kind = values.get("type", "").lower().split(";")[0].strip()
            if "alternate" in rel and kind in FEED_TYPES and values.get("href"):
                self.feeds.append((values["href"], values.get("title", "")))
        elif tag == "title" and not self.title:
            self._in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data


def _entry(name: str, url: str) -> dict[str, str]:
    return {"name": " ".join(name.split()) or url, "url": url, "description": ""}


def _download(url: str) -> tuple[bytes, str, str]:
    """The body, content type and final URL of *url*, bounded."""
    headers = {
        "User-Agent": f"dailyscout/{__version__} (+https://github.com/Vedoma/dailyscout)"
    }
    with requests.get(
        url, timeout=SOCKET_TIMEOUT_SECONDS, headers=headers, stream=True
    ) as response:
        response.raise_for_status()
        body = b""
        for chunk in response.iter_content(64 * 1024):
            body += chunk
            if len(body) > MAX_PAGE_BYTES:
                raise DiscoverError(f"{url} is larger than 2 MB; not read.")
        return body, response.headers.get("Content-Type", ""), response.url or url


def discover(url: str) -> list[dict[str, str]]:
    """The feed entries for the page at *url*, in page order.

    Raises:
        DiscoverError: The address is not http(s), the page cannot be read,
            or it announces no feed.
    """
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise DiscoverError(f"{url!r} is not an http(s) address.")
    host = (parts.hostname or "").lower()

    channel = _YOUTUBE_CHANNEL.match(parts.path) if host in _YOUTUBE_HOSTS else None
    if channel:
        return [
            _entry(
                f"YouTube {channel.group(1)}",
                YOUTUBE_FEED.format(channel=channel.group(1)),
            )
        ]

    try:
        body, content_type, final_url = run_with_deadline(
            lambda: _download(url), PAGE_DEADLINE_SECONDS, f"page {url}"
        )
    except DiscoverError:
        raise
    except Exception as exc:
        raise DiscoverError(f"Could not read {url}: {exc}") from None

    kind = content_type.lower().split(";")[0].strip()
    if "html" not in kind:
        parsed: Any = feedparser.parse(body)
        if parsed.get("version"):
            title = parsed.get("feed", {}).get("title", "")
            return [_entry(title, final_url)]

    links = _FeedLinks()
    links.feed(body.decode("utf-8", errors="replace"))
    entries: list[dict[str, str]] = []
    seen: set[str] = set()
    for href, title in links.feeds:
        absolute = urljoin(final_url, href)
        if urlsplit(absolute).scheme in ("http", "https") and absolute not in seen:
            seen.add(absolute)
            entries.append(_entry(title or links.title, absolute))
    if entries:
        return entries

    hint = ""
    if host in _YOUTUBE_HOSTS or (urlsplit(final_url).hostname or "").endswith(
        "youtube.com"
    ):
        hint = (
            " YouTube may have shown a consent page instead of the channel: use the "
            "channel's https://www.youtube.com/channel/UC… address instead."
        )
    raise DiscoverError(f"{url} announces no RSS or Atom feed.{hint}")


def render(entries: list[dict[str, str]]) -> str:
    """The entries as the JSON to paste into a region of the feed file."""
    return json.dumps(entries, indent=2, ensure_ascii=False) + "\n"

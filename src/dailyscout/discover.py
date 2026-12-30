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
from urllib.parse import urljoin

import feedparser
import requests

from . import __version__
from .helpers import run_with_deadline
from .safe_text import split_link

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


def _is_youtube(host: str) -> bool:
    """Whether *host* is youtube.com or one of its subdomains, never a lookalike."""
    host = host.lower()
    return host == "youtube.com" or host.endswith(".youtube.com")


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
    parts = split_link(url)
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
        try:
            absolute = urljoin(final_url, href)
        except ValueError:  # a malformed address on the page
            continue
        if split_link(absolute).scheme in ("http", "https") and absolute not in seen:
            seen.add(absolute)
            entries.append(_entry(title or links.title, absolute))
    if entries:
        return entries

    hint = ""
    if host in _YOUTUBE_HOSTS or _is_youtube(split_link(final_url).hostname or ""):
        hint = (
            " YouTube may have shown a consent page instead of the channel: use the "
            "channel's https://www.youtube.com/channel/UC… address instead."
        )
    raise DiscoverError(f"{url} announces no RSS or Atom feed.{hint}")


#: Hosts whose profile pages are X accounts.
X_HOSTS = frozenset(
    {"x.com", "www.x.com", "twitter.com", "www.twitter.com", "mobile.twitter.com"}
)

#: Paths on X that are not profiles.
_X_RESERVED = frozenset(
    {
        "home",
        "explore",
        "search",
        "i",
        "settings",
        "notifications",
        "messages",
        "intent",
    }
)

_X_HANDLE = re.compile(r"^/@?([A-Za-z0-9_]{1,15})/?$")

X_LOOKUP_URL = "https://api.x.com/2/users/by/username/{handle}"

#: Said whenever an X account is looked up (ADR-0028, @AC-x-8).
X_PAID_NOTE = (
    "This lookup was one paid user read on X. Add the entry to x.accounts; runs "
    "use its id and never look the handle up again."
)


def x_handle(url: str) -> str | None:
    """The handle of an X profile address, or ``None`` for anything else."""
    parts = split_link(url)
    if parts.scheme not in ("http", "https"):
        return None
    if (parts.hostname or "").lower() not in X_HOSTS:
        return None
    match = _X_HANDLE.match(parts.path)
    if not match or match.group(1).lower() in _X_RESERVED:
        return None
    return match.group(1)


def lookup_x_account(handle: str) -> dict[str, str]:
    """The ``{username, id}`` entry for *handle*: one paid user read (ADR-0028).

    Raises:
        DiscoverError: Without ``X_BEARER_TOKEN``, for an account X does not
            know, or when X refuses or fails the request.
    """
    import os

    token = os.environ.get("X_BEARER_TOKEN", "").strip()
    if not token:
        raise DiscoverError(
            "X_BEARER_TOKEN is not set; looking up an X account needs your X API token."
        )
    headers = {
        "Authorization": f"Bearer {token}",
        "User-Agent": f"dailyscout/{__version__}",
    }
    try:
        response = run_with_deadline(
            lambda: requests.get(
                X_LOOKUP_URL.format(handle=handle),
                headers=headers,
                timeout=SOCKET_TIMEOUT_SECONDS,
            ),
            PAGE_DEADLINE_SECONDS,
            f"X user {handle}",
        )
    except Exception as exc:
        raise DiscoverError(f"Could not reach X: {exc}") from None
    if response.status_code != 200:
        raise DiscoverError(f"X answered HTTP {response.status_code} for @{handle}.")
    try:
        user = response.json().get("data") or {}
    except ValueError:
        raise DiscoverError("X's answer was not JSON.") from None
    if not user.get("id"):
        raise DiscoverError(f"X has no account @{handle}.")
    return {"username": str(user.get("username") or handle), "id": str(user["id"])}


def render(entries: list[dict[str, str]]) -> str:
    """The entries as the JSON to paste into a region of the feed file."""
    return json.dumps(entries, indent=2, ensure_ascii=False) + "\n"

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Article text for summaries (ADR-0017).

Off unless ``fetch_article_text`` is set. Text extraction needs the optional
``fulltext`` extra, whose absence is reported before any work is done.
"""

import importlib.util
import logging
from typing import Any
from urllib.parse import SplitResult, urlsplit
from urllib.robotparser import RobotFileParser

import requests

from . import __version__
from .helpers import run_with_deadline
from .models import NewsArticle

logger = logging.getLogger(__name__)

#: The module the ``fulltext`` extra provides.
EXTRACTOR_MODULE = "trafilatura"

MISSING_EXTRA = (
    "fetch_article_text: needs the optional trafilatura package. "
    'Install it with: pip install "dailyscout[fulltext]" '
    "(in a source checkout: uv sync --extra fulltext), or set fetch_article_text to false"
)


def missing_extra(config: dict[str, Any]) -> str | None:
    """The problem to report when article text is on but cannot be extracted.

    Returns:
        A one-line problem naming the extra, or ``None`` when article text is
        off or the extra is installed.
    """
    if not config.get("fetch_article_text"):
        return None
    if importlib.util.find_spec(EXTRACTOR_MODULE) is None:
        return MISSING_EXTRA
    return None


def add_article_text(
    articles: list[NewsArticle],
    config: dict[str, Any],
    fetcher: "ArticleTextFetcher | None" = None,
) -> None:
    """Set each article's ``text`` from its page, capped, in place (TASK-035).

    Called for the articles that survived filtering, before summarising. An
    article whose page cannot or may not be read keeps ``text`` unset and is
    summarised from its description.
    """
    limit: int = config.get("article_text_max_chars", 4000)
    fetcher = fetcher or ArticleTextFetcher()
    for article in articles:
        # A feed that carried the article's content already gave its text
        # (ADR-0027); its page is not read again.
        if article.text:
            continue
        text = fetcher.text(article.link)
        if text:
            article.text = text[:limit]
    found = sum(1 for article in articles if article.text)
    logger.info("Article text: read for %d of %d article(s)", found, len(articles))


# ---------------------------------------------------------------------------
# Fetching (TASK-034)
# ---------------------------------------------------------------------------

#: The user agent robots.txt rules are matched against.
ROBOTS_AGENT = "dailyscout"

#: Longest a single connect or read may block (NFR-001), as for feeds.
SOCKET_TIMEOUT_SECONDS = 10

#: Longest one page, or one robots.txt, may take in total.
PAGE_DEADLINE_SECONDS = 30

#: Larger responses are not parsed.
MAX_PAGE_BYTES = 2 * 1024 * 1024

#: Shorter extractions are a menu, a cookie notice or a paywall stub, not an
#: article; the teaser serves the model better.
MIN_TEXT_CHARS = 200


class _Unreadable(Exception):
    """A page that is fetched successfully but must not be parsed."""


class ArticleTextFetcher:
    """Read articles' pages politely and extract their text (ADR-0017).

    One instance serves one run, so each host's ``robots.txt`` is read at
    most once. :meth:`text` never raises: a page that cannot or may not be
    read yields ``None``, and the article keeps its description.
    """

    def __init__(self) -> None:
        # Per host: a parsed robots.txt, or True / False to allow / refuse all.
        self._robots: dict[str, RobotFileParser | bool] = {}
        self._headers = {
            "User-Agent": f"{ROBOTS_AGENT}/{__version__} (+https://github.com/Vedoma/dailyscout)"
        }

    def text(self, url: str) -> str | None:
        """The article text at *url*, or ``None`` with the reason logged at INFO."""
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            logger.info(
                "Article text skipped for %s: not an http(s) link", url or "(no link)"
            )
            return None
        if not self._allowed(parts, url):
            logger.info("Article text skipped for %s: disallowed by robots.txt", url)
            return None
        try:
            html = run_with_deadline(
                lambda: self._download(url), PAGE_DEADLINE_SECONDS, f"article {url}"
            )
        except Exception as exc:
            logger.info("Article text unavailable for %s: %s", url, exc)
            return None
        text = _extract(html, url)
        if not text:
            logger.info(
                "Article text unavailable for %s: no readable text on the page", url
            )
            return None
        return text

    def _allowed(self, parts: SplitResult, url: str) -> bool:
        host = f"{parts.scheme}://{parts.netloc}"
        if host not in self._robots:
            self._robots[host] = self._read_robots(f"{host}/robots.txt")
        rules = self._robots[host]
        if isinstance(rules, bool):
            return rules
        return rules.can_fetch(ROBOTS_AGENT, url)

    def _read_robots(self, robots_url: str) -> RobotFileParser | bool:
        """Parse a host's robots.txt with urllib.robotparser's conventions.

        401 and 403 disallow everything; any other failure, including one that
        times out, allows everything (ADR-0017).
        """
        try:
            response = run_with_deadline(
                lambda: requests.get(
                    robots_url, timeout=SOCKET_TIMEOUT_SECONDS, headers=self._headers
                ),
                PAGE_DEADLINE_SECONDS,
                f"robots {robots_url}",
            )
        except Exception:
            return True
        if response.status_code in (401, 403):
            return False
        if response.status_code >= 400:
            return True
        parser = RobotFileParser(robots_url)
        parser.parse(response.text.splitlines())
        return parser

    def _download(self, url: str) -> str:
        with requests.get(
            url, timeout=SOCKET_TIMEOUT_SECONDS, headers=self._headers, stream=True
        ) as response:
            response.raise_for_status()
            content_type = response.headers.get("Content-Type", "")
            if not content_type.lower().startswith("text/html"):
                raise _Unreadable(f"not HTML ({content_type or 'no content type'})")
            body = b""
            for chunk in response.iter_content(64 * 1024):
                body += chunk
                if len(body) > MAX_PAGE_BYTES:
                    raise _Unreadable(
                        f"larger than {MAX_PAGE_BYTES // (1024 * 1024)} MB"
                    )
            return body.decode(response.encoding or "utf-8", errors="replace")


def _extract(html: str, url: str) -> str | None:
    """The page's main text, without navigation and other boilerplate."""
    import trafilatura

    try:
        text = trafilatura.extract(
            html,
            url=url,
            include_comments=False,
            include_tables=False,
            favor_precision=True,
        )
    except Exception as exc:  # a parser bug must not cost the run its summary
        logger.info("Article text unavailable for %s: extraction failed: %s", url, exc)
        return None
    text = (text or "").strip()
    return text if len(text) >= MIN_TEXT_CHARS else None

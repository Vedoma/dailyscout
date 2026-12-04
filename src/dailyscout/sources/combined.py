# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Several sources serving one run (ADR-0015).

Not a registered source: ``create_source`` builds one when ``source`` is a
list, so ``pipeline.py`` still holds a single :class:`SourceAdapter`.
"""

import logging
from typing import Any

from ..models import NewsArticle
from .base import SourceAdapter

logger = logging.getLogger(__name__)


class CombinedSource(SourceAdapter):
    """Fetch from each source in order and merge, first-listed wins.

    A story is the same when it has the same link, or the same title once
    lower-cased and stripped, the rule RSS applies within a run. A source
    that raises is logged and contributes nothing; the others still run.
    """

    def __init__(self, sources: list[tuple[str, SourceAdapter]]) -> None:
        """Build from ``(name, adapter)`` pairs, in the order they were listed.

        Args:
            sources: The configured name of each source, for logs, and its
                constructed adapter.
        """
        self._sources = sources

    def parts(self, name: str) -> list[tuple[str, SourceAdapter]]:
        """Each listed source with its configured name, in list order."""
        return list(self._sources)

    def fetch(self, config: dict[str, Any]) -> list[NewsArticle]:
        """Fetch from every source and merge the results.

        Args:
            config: Pipeline configuration, passed unchanged to each source.

        Returns:
            Each story once, in list order. Empty when no source contributed.
        """
        merged: list[NewsArticle] = []
        seen_links: set[str] = set()
        seen_titles: set[str] = set()
        for name, source in self._sources:
            try:
                articles = source.fetch(config)
            except Exception as exc:
                logger.error("Source %r failed and was skipped: %s", name, exc)
                continue
            kept = 0
            for article in articles:
                title = article.title.lower().strip()
                if (article.link and article.link in seen_links) or (
                    title and title in seen_titles
                ):
                    continue
                if article.link:
                    seen_links.add(article.link)
                if title:
                    seen_titles.add(title)
                merged.append(article)
                kept += 1
            logger.info(
                "Source %r: %d article(s), %d new to this run",
                name,
                len(articles),
                kept,
            )
        return merged

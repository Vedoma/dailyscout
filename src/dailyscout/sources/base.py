# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Abstract base class for source adapters.

All data sources (RSS, and future HackerNews/Reddit adapters) implement
the :class:`SourceAdapter` interface defined here.
"""

import logging
from abc import ABC, abstractmethod
from typing import Any

from ..helpers import error_name
from ..models import NewsArticle, SourceCheck

logger = logging.getLogger(__name__)


class SourceAdapter(ABC):
    """Interface that all source adapters must implement.

    Concrete subclasses are responsible for fetching raw articles and
    populating the core :class:`~dailyscout.models.NewsArticle` fields
    (``title``, ``link``, ``description``, ``published``, ``source``,
    ``region``).  LLM-populated fields (``relevance_score``, ``category``,
    ``reasoning``, ``summary``) are left at their defaults.
    """

    @classmethod
    def from_env(cls) -> "SourceAdapter":
        """Construct the adapter from the environment.

        The default assumes no credentials are needed, which is true of RSS.
        Adapters reading an authenticated API override this (ADR-0010).
        """
        return cls()  # type: ignore[call-arg]

    @abstractmethod
    def fetch(self, config: dict[str, Any]) -> list[NewsArticle]:
        """Fetch articles from this source.

        Args:
            config: Pipeline configuration dictionary.

        Returns:
            A de-duplicated list of articles newer than the configured
            ``hours_back`` window.
        """
        ...

    # Paid sources (ADR-0028). Not abstract: a free source spends nothing and
    # a source written before them keeps working.
    def usage(self) -> dict[str, int]:
        """The paid units this adapter used in the run, e.g. ``{"post_read": 87}``."""
        return {}

    def set_budget(self, remaining: float | None, prices: dict[str, float]) -> None:
        """Bound what the next :meth:`fetch` may spend.

        Called by the pipeline before fetching, with what is left of this
        source's monthly budget (``None`` when it has none) and its prices
        per unit from ``prices.sources``. The default ignores both.
        """

    def parts(self, name: str) -> list[tuple[str, "SourceAdapter"]]:
        """This adapter's configured sources, each with its name.

        A single source is one part named *name*; a combined source lists
        its own (ADR-0015), so budgets and usage reach each by its name.
        """
        return [(name, self)]

    # What answered (ADR-0036). Not abstract: a source that does not say counts
    # as one, by its configured name; see :func:`source_checks`.
    def checks(self) -> list[SourceCheck]:
        """What the last :meth:`fetch` asked, and whether each part answered.

        One entry per feed, account or catalog. One that failed did not answer,
        and nor did one whose answer was not what was asked for; one with
        nothing new did. ``problem`` says why not, and holds no address, since
        a feed's may be secret.
        """
        raise NotImplementedError(f"{type(self).__name__} does not report checks")


def source_checks(
    name: str,
    source: SourceAdapter,
    articles: list[NewsArticle],
    error: Exception | None = None,
) -> list[SourceCheck]:
    """What *source*, configured as *name*, asked in the fetch that just ended.

    *error* is what its fetch raised, if it did.
    """
    if error is not None:
        return [SourceCheck(name, False, problem=error_name(error))]
    if getattr(type(source), "checks", None) in (None, SourceAdapter.checks):
        return [SourceCheck(name, True, len(articles))]
    try:
        return list(source.checks())
    except Exception as exc:  # noqa: BLE001 - a report never costs the articles
        logger.warning("Source %r could not say what answered: %s", name, exc)
        return [SourceCheck(name, True, len(articles))]

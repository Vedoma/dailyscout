# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Abstract base class for source adapters.

All data sources (RSS, and future HackerNews/Reddit adapters) implement
the :class:`SourceAdapter` interface defined here.
"""

from abc import ABC, abstractmethod
from typing import Any

from ..models import NewsArticle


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

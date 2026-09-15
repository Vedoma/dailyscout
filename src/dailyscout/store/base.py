# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Abstract base class for article stores.

Implements the interface half of ADR-0011.  Storage is the most expensive
decision in this milestone to reverse once real data exists, so the engine sits
behind this interface and is resolved through the ADR-0010 registry — a
downstream consumer with different scaling needs can supply another backend
without forking.

The vocabulary is deliberately about *delivery*, not fetching: an article is
"seen" only once it has actually reached a destination (``@AC-memory-2``).
Recording at fetch time would mean a failed delivery silently loses stories
nobody read, which is a worse failure than the duplicate this exists to remove.
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from ..models import NewsArticle


class StoreError(RuntimeError):
    """Raised when the store cannot be opened or used.

    Deliberately fatal to a run (``@AC-memory-8``): continuing statelessly would
    re-deliver everything and present as a deduplication bug rather than a
    storage problem.
    """


class ArticleStore(ABC):
    """Durable record of what has been delivered."""

    @classmethod
    def from_env(cls) -> "ArticleStore":
        """Construct from the environment; see :class:`LLMAdapter.from_env`."""
        return cls()  # type: ignore[call-arg]

    @abstractmethod
    def open(self, config: dict[str, Any]) -> None:
        """Prepare the store for use, creating it if absent.

        Raises:
            StoreError: If the store cannot be created or opened.
        """

    @abstractmethod
    def has_delivered(self, link: str) -> bool:
        """Return whether ``link`` has already been delivered."""

    @abstractmethod
    def record_delivery(self, articles: list[NewsArticle]) -> None:
        """Record ``articles`` as delivered, with their scores and summaries.

        Called only after delivery succeeds.
        """

    @abstractmethod
    def delivered_between(self, start: datetime, end: datetime) -> list[NewsArticle]:
        """Return articles delivered in the half-open interval ``[start, end)``.

        Not used by the digest pipeline; this is the read path period reporting
        will consume (milestone M2).  Specified here so the interface is settled
        before a second implementation exists.
        """

    @abstractmethod
    def prune(self, older_than: datetime) -> int:
        """Delete records delivered before ``older_than``; return the count.

        Must never delete anything at or after ``older_than``.
        """

    @abstractmethod
    def close(self) -> None:
        """Release any resources held by the store."""

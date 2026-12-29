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
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from ..models import Coverage, Impact, ImpactCheck, NewsArticle


class StoreError(RuntimeError):
    """Raised when the store cannot be opened or used.

    Deliberately fatal to a run (``@AC-memory-8``): continuing statelessly would
    re-deliver everything and present as a deduplication bug rather than a
    storage problem.
    """


@dataclass(frozen=True)
class KBCitation:
    """The minimal record of an article the knowledge base cites (ADR-0023).

    Kept apart from delivered history, so it outlives pruning (``@AC-kb-4``).
    ``build_id`` is the build that sent it, set by the store when read back.
    """

    link: str
    title: str
    source: str
    published: str
    delivered_at: str
    build_id: int | None = None
    #: the source's region key (ADR-0031)
    region: str = ""
    #: ``False`` for an article kept for the knowledge base but never
    #: delivered (ADR-0031); ``delivered_at`` is then when it was kept
    delivered: bool = True


#: The kinds of mention the knowledge base stores (ADR-0023, ADR-0031).
MENTION_KINDS = ("organisation", "theme", "topic", "place")


@dataclass(frozen=True)
class KBMention:
    """One thing an article says about something, or one theme it matches.

    ``kind`` is one of :data:`MENTION_KINDS`. A theme has no statement; an
    organisation, a topic or a place has one. ``build_id`` is set by the
    store when the mention is read back.
    """

    link: str
    kind: str
    name: str
    statement: str = ""
    build_id: int | None = None


@dataclass(frozen=True)
class KBPending:
    """An article not yet sent for extraction, with when it was delivered.

    ``delivered`` is ``False`` for an article kept but never delivered
    (ADR-0031); ``delivered_at`` is then when it was kept.
    """

    article: NewsArticle
    delivered_at: str
    delivered: bool = True

    def citation(self) -> KBCitation:
        return KBCitation(
            link=self.article.link,
            title=self.article.title,
            source=self.article.source,
            published=self.article.published,
            delivered_at=self.delivered_at,
            region=self.article.region,
            delivered=self.delivered,
        )


@dataclass(frozen=True)
class KBBuild:
    """A build that extracted at least one article."""

    id: int
    finished_at: str


@dataclass(frozen=True)
class UsageEntry:
    """What one command used of one model, as kept in the usage ledger (ADR-0026).

    Tokens, never money: a period is costed at the prices configured when it
    is read, so a corrected price corrects history.
    """

    recorded_at: datetime
    command: str
    model: str
    calls: int
    input_tokens: int
    output_tokens: int
    calls_without_counts: int = 0
    kind: str = "model"
    unit: str = ""


@dataclass(frozen=True)
class KBSnapshot:
    """Everything the knowledge base is rendered from, in a fixed order."""

    citations: list[KBCitation] = field(default_factory=list)
    mentions: list[KBMention] = field(default_factory=list)
    builds: list[KBBuild] = field(default_factory=list)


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

    # The knowledge base (ADR-0023). Not abstract, so a third-party store keeps
    # working; `dailyscout kb build` reports that it is unsupported instead.

    def _kb_unsupported(self) -> NotImplementedError:
        return NotImplementedError(
            f"{type(self).__name__} does not support the knowledge base"
        )

    def kb_pending(self, limit: int, scope: str = "delivered") -> list[KBPending]:
        """Return up to ``limit`` articles never sent for extraction.

        Oldest first, one per link. With ``scope="delivered"``, delivered
        articles only; with ``"kept"`` (ADR-0031), collected and kept articles
        too, a delivered one taking precedence over its collected copy.
        """
        raise self._kb_unsupported()

    def kb_pending_count(self, scope: str = "delivered") -> int:
        """Return how many links :meth:`kb_pending` could still return."""
        raise self._kb_unsupported()

    def kb_sync_delivered(self) -> int:
        """Mark cited articles delivered once they have been; return how many.

        A kept article a later run delivers is cited as delivered from the
        next build on (ADR-0031). The default does nothing.
        """
        return 0

    def kb_record_build(
        self,
        finished_at: str,
        extracted: list[KBPending],
        mentions: list[KBMention],
    ) -> int | None:
        """Record one build's extractions atomically; return its build id.

        Every article in ``extracted`` is marked extracted and cited, whether or
        not it produced a mention, so it never reaches the model again. Returns
        ``None``, recording nothing, when ``extracted`` is empty.
        """
        raise self._kb_unsupported()

    def kb_snapshot(self) -> KBSnapshot:
        """Return every citation, mention and build, in a fixed order."""
        raise self._kb_unsupported()

    def kb_article_texts(
        self, links: list[str]
    ) -> dict[str, tuple[str | None, str | None]]:
        """Return ``{link: (summary, reason)}`` for each link still in history.

        The latest delivery's values; for an article collected or kept but
        never delivered, its summary, or its feed snippet when it has none
        (ADR-0031). A pruned or unknown link is absent (ADR-0024). The default
        returns nothing, so a store without it still answers questions, from
        the knowledge-base statements alone.
        """
        return {}

    # Collection and scheduled delivery (ADR-0025). Not abstract, so a
    # third-party store keeps working; a weekly or monthly schedule with a
    # store that does not support them fails before fetching.
    def supports_collection(self) -> bool:
        """Whether this store implements every collection method below."""
        return False

    def _collection_unsupported(self) -> NotImplementedError:
        return NotImplementedError(
            f"{type(self).__name__} does not support collecting articles"
        )

    def record_collection(
        self, articles: list[NewsArticle], at: datetime | None = None
    ) -> None:
        """Keep ``articles`` as collected at ``at`` (now by default)."""
        raise self._collection_unsupported()

    def has_collected(self, link: str) -> bool:
        """Return whether ``link`` has been collected."""
        raise self._collection_unsupported()

    def record_kept(
        self, articles: list[NewsArticle], at: datetime | None = None
    ) -> None:
        """Keep ``articles`` for the knowledge base only, at ``at`` (now).

        A kept article is never delivered or reported (ADR-0031). A link
        already kept, collected or delivered is skipped.
        """
        raise NotImplementedError(
            f"{type(self).__name__} cannot keep articles for the knowledge base"
        )

    def collected_since(self, start: datetime) -> list[NewsArticle]:
        """Return the articles collected after ``start`` and never delivered.

        Highest score first; ties earliest collected, then by link.
        """
        raise self._collection_unsupported()

    def collected_between(self, start: datetime, end: datetime) -> list[NewsArticle]:
        """Return the articles collected in ``[start, end)``, delivered or not."""
        raise self._collection_unsupported()

    def last_delivery_at(self) -> datetime | None:
        """Return when the latest delivery, empty or not, was recorded."""
        raise self._collection_unsupported()

    def record_empty_delivery(self, at: datetime | None = None) -> None:
        """Record a delivery of nothing, closing a period that collected nothing."""
        raise self._collection_unsupported()

    # The usage ledger (ADR-0026). Not abstract: a store without it keeps no
    # usage, and `dailyscout cost` says so.
    def record_usage(
        self, command: str, usage: dict[str, Any], at: datetime | None = None
    ) -> None:
        """Keep what *command* used, ``{model: ModelUsage}``, at *at* (now).

        The default keeps nothing.
        """

    def record_source_usage(
        self,
        command: str,
        source: str,
        units: dict[str, int],
        at: datetime | None = None,
    ) -> None:
        """Keep what a paid *source* used, ``{unit: count}`` (ADR-0028).

        Kept as entries of kind ``source``: the source's name in ``model``,
        the unit in ``unit`` and the count in ``calls``. The default keeps
        nothing.
        """

    def usage_between(self, start: datetime, end: datetime) -> list[UsageEntry]:
        """Return the usage kept in ``[start, end)``, oldest first."""
        raise NotImplementedError(f"{type(self).__name__} does not keep usage")

    # Impact on the reader's stakes (ADR-0034, ADR-0035, ADR-0036). Not
    # abstract, so a third-party store keeps working; a configuration with
    # stakes and a store that does not support them fails before fetching.
    def supports_impact(self) -> bool:
        """Whether this store implements every impact method below."""
        return False

    def _impact_unsupported(self) -> NotImplementedError:
        return NotImplementedError(
            f"{type(self).__name__} does not support impact on stakes"
        )

    def record_impacts(
        self,
        impacts: list[Impact],
        checks: list[ImpactCheck],
        at: datetime | None = None,
    ) -> list[Impact]:
        """Record one run's impacts and checks atomically, at ``at`` (now).

        Returns the impacts with their ids. A check replaces an earlier one of
        the same link, but one pending again keeps the time it was first. One
        with no link is skipped, as it cannot be found again.
        """
        raise self._impact_unsupported()

    def impacts_between(
        self, start: datetime, end: datetime, stake: str | None = None
    ) -> list[Impact]:
        """Return the impacts found in ``[start, end)``, newest first.

        With ``stake``, only that stake's, its name compared ignoring case.
        """
        raise self._impact_unsupported()

    def untold_impacts(self) -> list[Impact]:
        """Return the impacts the reader has not been told of, oldest first.

        One that repeats an earlier impact is never returned, even after the
        earlier one has been pruned: the event is not new.
        """
        raise self._impact_unsupported()

    def record_told(
        self,
        ids: list[int],
        by: str,
        articles: list[NewsArticle],
        at: datetime | None = None,
    ) -> None:
        """Record that the reader was told of ``ids``, by ``alert`` or ``digest``.

        ``articles`` are recorded as delivered in the same transaction, so no
        digest repeats them; one delivered before keeps its record. The delivery log is untouched: an alert does not
        make a scheduled digest any less due.
        """
        raise self._impact_unsupported()

    def told_since(self, start: datetime, by: str = "alert") -> int:
        """Return how many impacts were told by ``by`` at or after ``start``."""
        raise self._impact_unsupported()

    def checks_between(
        self, start: datetime, end: datetime, outcome: str
    ) -> list[ImpactCheck]:
        """Return the checks recorded in ``[start, end)`` with ``outcome``, newest first."""
        raise self._impact_unsupported()

    def pending_checks(self) -> list[ImpactCheck]:
        """Return every article still to be judged, oldest first, with itself."""
        raise self._impact_unsupported()

    def judged_links(self, links: list[str]) -> set[str]:
        """Return which of ``links`` have been judged."""
        raise self._impact_unsupported()

    def record_coverage(self, coverage: Coverage) -> None:
        """Keep what one run looked at, at ``coverage.at`` (now)."""
        raise self._impact_unsupported()

    def coverage_between(self, start: datetime, end: datetime) -> list[Coverage]:
        """Return the coverage recorded in ``[start, end)``, oldest first."""
        raise self._impact_unsupported()

    # Links scored as irrelevant (ADR-0035). A store without them remembers
    # nothing, so such an article is scored again, as it always was.
    def remember_scored(
        self, links: list[str], fingerprint: str, at: datetime | None = None
    ) -> None:
        """Remember ``links`` as irrelevant when judged by ``fingerprint``.

        Forgotten after 30 days. The default remembers nothing.
        """

    def scored_links(self, links: list[str], fingerprint: str) -> set[str]:
        """Return which of ``links`` are remembered with ``fingerprint``."""
        return set()

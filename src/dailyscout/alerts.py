# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Interrupting the reader, rarely (ADR-0035).

Only a confirmed direct impact interrupts, a few times a day at most, in one
message per run. Everything else waits for the digest, and so does what the
destination refuses: an impact counts as told only once a message holding it
has been accepted, so nothing is lost and nothing is told twice.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import TYPE_CHECKING, Any

from .delivery.base import DeliveryAdapter
from .helpers import error_name
from .models import Briefing, NewsArticle
from .safe_text import plain
from .schedule import alert_title
from .store.base import ArticleStore, StoreError

if TYPE_CHECKING:
    from .impact import ImpactWatch, Telling

logger = logging.getLogger(__name__)

#: Impacts an alert may tell of in any 24 hours, unless the reader says.
MAX_PER_DAY = 3


def alert_limit(config: dict[str, Any]) -> int:
    """How many impacts may interrupt the reader in 24 hours; 0 is never."""
    limit: int = config.get("alerts", {}).get("max_per_day", MAX_PER_DAY)
    return limit


def digest_platform(config: dict[str, Any]) -> str:
    """The delivery adapter the digest goes to."""
    platform: str = config.get("delivery_platform", "slack")
    return platform


def alert_platform(config: dict[str, Any]) -> str:
    """The delivery adapter alerts go to: the digest's, unless one is named."""
    platform: str = config.get("alerts", {}).get(
        "delivery_platform", digest_platform(config)
    )
    return platform


class Alerts:
    """Sends a run's alerts, within the reader's limit.

    *delivery* is ``None`` in a dry run, which prints what would be sent.
    """

    def __init__(
        self,
        config: dict[str, Any],
        delivery: DeliveryAdapter | None,
        store: ArticleStore,
    ) -> None:
        self._limit = alert_limit(config)
        self._platform = alert_platform(config)
        self._same_place = self._platform == digest_platform(config)
        self._delivery = delivery
        self._store = store

    def send(
        self, watch: "ImpactWatch", known: list[NewsArticle], digest_due: bool
    ) -> None:
        """Tell the reader now of what may not wait for the digest.

        With a digest due at the same place, the impacts open that instead, so
        the reader gets one message, not two (``@AC-alert-11``). A failure marks
        the run as failed, and never stops the digest.
        """
        if self._limit == 0 or (digest_due and self._same_place):
            return
        telling = watch.alerting(self._limit, known)
        if self._delivery is None:
            self._preview(telling)
        elif telling.impacts and not self._deliver(telling):
            watch.failed = True
            return
        if telling.impacts:
            watch.told(telling.impacts)
            if self._delivery is not None and not self._record(telling):
                watch.failed = True
        if telling.waiting and self._delivery is not None:
            logger.info(
                "Alerts: %d more direct impact(s) wait, with a limit of %d in 24 hours",
                telling.waiting,
                self._limit,
            )

    def _deliver(self, telling: "Telling") -> bool:
        assert self._delivery is not None  # nosec B101 - narrows the type
        briefing = Briefing(alert_title(datetime.now().date()), telling.impacts)
        try:
            sent = self._delivery.deliver(self._delivery.format_briefing(briefing))
        except Exception as exc:  # noqa: BLE001 - the digest must still go out
            logger.error("Sending the alert failed: %s", error_name(exc))
            sent = False
        if not sent:
            logger.error(
                "The alert was not accepted. Its %d impact(s) still count as not "
                "told: the next run sends them, or the next digest opens with them.",
                len(telling.impacts),
            )
        return sent

    def _record(self, telling: "Telling") -> bool:
        ids = [i.id for i in telling.impacts if i.id is not None]
        try:
            self._store.record_told(ids, "alert", telling.reports)
        except StoreError as exc:
            # Already out, so it can only be made loud, as for a digest.
            logger.error(
                "The alert was sent, but could not be recorded: %s. It may be "
                "sent again.",
                exc,
            )
            return False
        logger.info("Alerted you to %d direct impact(s)", len(telling.impacts))
        return True

    def _preview(self, telling: "Telling") -> None:
        print(
            f"[dry-run] {len(telling.impacts)} direct impact(s) would be sent "
            f"now, as an alert to {self._platform}."
        )
        for impact in telling.impacts:
            print(f"  {plain(impact.stake)}: {plain(impact.effect)}")
        if telling.waiting:
            print(
                f"  {telling.waiting} more would wait: at most {self._limit} "
                "in 24 hours."
            )

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""One run's look at what the news means for the reader's stakes (ADR-0034).

Between scoring and summarising, the articles marked for a stake are judged,
and what became of each is recorded: an impact, set aside with a reason, or
still to be judged. Judging is never allowed to cost the reader their digest: a
failure leaves articles for the next run and the run goes on.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from typing import Any

from .alerts import Alerts
from .article_text import add_article_text, add_substack_text
from .coverage import Look
from .delivery._briefing import report_size, shown_reports
from .delivery.base import DeliveryAdapter
from .llm.base import LLMAdapter
from .models import Impact, ImpactCheck, NewsArticle, Stake
from .stakes import resolve_stakes, stake_names
from .store.base import ArticleStore, StoreError

logger = logging.getLogger(__name__)

#: How far back an event counts as already reported (ADR-0034).
EARLIER_DAYS = 30

#: How long an article that cannot be judged is tried again. Without a bound,
#: one the model never answers for would cost a call on every run.
RETRY_DAYS = 3
NOT_JUDGED = f"It could not be judged within {RETRY_DAYS} days."

#: Room for impacts in one message: about half of the 28 KB Teams accepts, the
#: least of the built-in platforms, so that the stories fit beside them.
MESSAGE_BYTES = 14_000


@dataclass
class Findings:
    """What one run found for the stakes, with the counts of ADR-0036.

    ``newly_over`` and ``newly_unjudged`` are the part of ``over_limit`` and
    ``unjudged`` that no earlier run had left as well.
    """

    impacts: list[Impact] = field(default_factory=list)
    marked: int = 0
    judged: int = 0
    over_limit: int = 0
    unjudged: int = 0
    near_misses: int = 0
    given_up: int = 0
    newly_over: int = 0
    newly_unjudged: int = 0


@dataclass
class Telling:
    """What the next message says of the stakes (ADR-0034, ADR-0035).

    Attributes:
        impacts: What to show, grouped by stake, direct before possible.
        waiting: How many had no room and wait for the next message.
        links: Articles that are never shown as stories: those of every recent
            impact, whether shown now, waiting, or told before.
        checked: The statement of what was checked (ADR-0036).
    """

    impacts: list[Impact] = field(default_factory=list)
    waiting: int = 0
    links: set[str] = field(default_factory=set)
    checked: str = ""

    @property
    def note(self) -> str:
        """What was checked, then what to say of the impacts left out, if any."""
        paragraphs = [self.checked] if self.checked else []
        if self.waiting:
            more = "impact is" if self.waiting == 1 else "impacts are"
            paragraphs.append(
                f"{self.waiting} more {more} waiting for the next digest."
            )
        return "\n".join(paragraphs)

    @property
    def reports(self) -> list[NewsArticle]:
        """The articles under the impacts, each once, as they are to be recorded.

        Why each was shown is the stake it affects, not its score. None was
        summarised, so its description stands in, as when summarising fails.
        """
        reports: dict[str, NewsArticle] = {}
        for impact in self.impacts:
            for a in impact.articles:
                snippet = f"{a.description[:200]}…" if a.description else None
                reports.setdefault(
                    a.link,
                    replace(
                        a,
                        reasoning=f"It affects what you have at stake: {impact.stake}.",
                        summary=a.summary or snippet,
                    ),
                )
        return list(reports.values())

    def stories(self, articles: list[NewsArticle]) -> list[NewsArticle]:
        """*articles* without those that belong to an impact."""
        return [a for a in articles if not a.link or a.link not in self.links]


def unsupported(
    llm: LLMAdapter, store: ArticleStore, delivery: DeliveryAdapter | None
) -> str | None:
    """Why this configuration cannot watch stakes, or ``None`` when it can.

    *delivery* is ``None`` in a dry run, which sends nothing.
    """
    if getattr(type(llm), "assess_impact", None) is LLMAdapter.assess_impact:
        return (
            f"{type(llm).__name__} cannot judge impact, which stakes need. Use a "
            "built-in llm_provider, or remove stakes."
        )
    if not store.supports_impact():
        return (
            f"{type(store).__name__} cannot keep impacts, which stakes need. Use the "
            "sqlite store, or remove stakes."
        )
    if delivery is not None and not delivery.supports_briefing():
        return (
            f"{type(delivery).__name__} cannot show impacts, which stakes need. Use a "
            "built-in delivery_platform, or remove stakes."
        )
    return None


class ImpactWatch:
    """Judges a run's articles against the stakes watched, and records the result.

    Attributes:
        findings: What the run found; set by :meth:`judge`.
        failed: Whether the result could not be recorded, which fails the run.
        text_sought: ids of the articles whose page text was already sought, so
            that no page is read twice in a run.
        alerts: What sends the run's alerts, or ``None`` to send none.
        look: What the run looked at, for the statement of what was checked.
        seen: Links an earlier run already had scored, and may have left.
    """

    def __init__(
        self,
        stakes: list[Stake],
        llm: LLMAdapter,
        store: ArticleStore,
        config: dict[str, Any],
    ) -> None:
        self.stakes = stakes
        self.findings = Findings()
        self.failed = False
        self.text_sought: set[int] = set()
        self.alerts: Alerts | None = None
        self.look: Look | None = None
        self.seen: set[str] = set()
        self._told: set[object] = set()
        self._told_links: set[str] = set()
        self._llm = llm
        self._store = store
        self._config = config

    @classmethod
    def of(
        cls, config: dict[str, Any], llm: LLMAdapter, store: ArticleStore
    ) -> "ImpactWatch | None":
        """The watch *config* asks for, or ``None`` when no stake is watched.

        Stakes that have all ended still get one while an impact found before
        they did is untold; it judges nothing.
        """
        stakes, _ = resolve_stakes(config)
        watch = cls(stakes, llm, store, config)
        if stakes:
            return watch
        ended = bool(config.get("stakes")) and store.supports_impact()
        return watch if ended and watch._untold() else None

    def judge(
        self, articles: list[NewsArticle], now: datetime, record: bool = True
    ) -> Findings:
        """Judge the marked *articles* and any left over from an earlier run.

        With ``record=False``, for a dry run, nothing is stored.
        """
        if not self.stakes:
            return self.findings
        waiting = {check.link: check for check in self._store.pending_checks()}
        chosen = self._choose(articles, waiting)
        limit: int = self._config.get("impact_max_per_run", 20)
        over, chosen = chosen[limit:], chosen[:limit]
        known = self.seen | set(waiting)
        self.findings = found = Findings(
            marked=len(chosen) + len(over),
            over_limit=len(over),
            newly_over=sum(1 for a in over if a.link not in known),
        )
        if not chosen:
            return found

        self._add_text([a for a in chosen if a.link not in waiting])
        try:
            results = self._llm.assess_impact(
                chosen, self.stakes, self._earlier(now), self._config
            )
        except Exception as exc:  # noqa: BLE001 - judging never costs the digest
            logger.error("Judging impact failed: %s — left for the next run", exc)
            results = []

        found.impacts = [i for i in results if i.level != "none"]
        checks = self._checks(chosen, results, waiting, now)
        pending = [c.link for c in checks if c.outcome == "pending"]
        found.unjudged = len(pending)
        found.newly_unjudged = sum(1 for link in pending if link not in known)
        found.given_up = sum(1 for c in checks if c.reason == NOT_JUDGED)
        found.near_misses = (
            sum(1 for c in checks if c.outcome == "aside") - found.given_up
        )
        found.judged = len(chosen) - found.unjudged - found.given_up
        if record:
            try:
                found.impacts = self._store.record_impacts(
                    found.impacts, checks, at=now
                )
            except StoreError as exc:
                logger.error("%s", exc)
                self.failed = True
        self._log()
        return found

    def telling(self, known: Iterable[NewsArticle] = ()) -> Telling:
        """What the next digest tells of the stakes.

        *known* are articles held in full: the store keeps only the link,
        title, source and date of an impact's.
        """
        untold, links = self._tellable(known)
        # Direct first, then the longest waiting: what had no room last time
        # leads the next message.
        untold.sort(key=lambda i: i.level != "direct")
        chosen = _fitting(untold)
        return Telling(
            impacts=chosen,
            waiting=len(untold) - len(chosen),
            links=links,
            checked=self.look.statement() if self.look is not None else "",
        )

    def alerting(self, limit: int, known: Iterable[NewsArticle] = ()) -> Telling:
        """What may interrupt the reader now, at most *limit* in 24 hours.

        Only a direct impact whose quote was found, on an event that is new and
        not told (ADR-0035). The most reported go first, then the longest
        waiting. The rest stay untold.
        """
        now = datetime.now(timezone.utc)
        sent = self._store.told_since(now - timedelta(hours=24), "alert")
        untold, links = self._tellable(known)
        urgent = [i for i in untold if i.level == "direct" and i.confirmed]
        urgent.sort(key=lambda i: -len(i.articles))
        chosen = _fitting(urgent[: max(0, limit - sent)])
        return Telling(impacts=chosen, waiting=len(urgent) - len(chosen), links=links)

    @property
    def alerted(self) -> bool:
        """Whether this run has already told the reader something."""
        return bool(self._told)

    def told(self, impacts: list[Impact]) -> None:
        """Leave *impacts* out of what the rest of this run tells."""
        self._told |= {_key(impact) for impact in impacts}
        self._told_links |= {a.link for i in impacts for a in i.articles if a.link}

    def untold_articles(self, articles: list[NewsArticle]) -> list[NewsArticle]:
        """*articles* without those this run has already told of."""
        return [a for a in articles if a.link not in self._told_links]

    def _tellable(self, known: Iterable[NewsArticle]) -> tuple[list[Impact], set[str]]:
        """The untold impacts, oldest first, each with every report of its event,
        and the links of the articles that belong to any recent impact.
        """
        now = datetime.now(timezone.utc)
        names = stake_names(self._config)
        # Not those on a stake since removed, whose articles are stories again.
        recent = [
            impact
            for impact in self._store.impacts_between(
                now - timedelta(days=EARLIER_DAYS), now + timedelta(seconds=1)
            )
            if impact.stake.casefold() in names
        ]
        # Later reports of the same event belong to the impact they repeat.
        later: dict[int | None, list[NewsArticle]] = {}
        for impact in reversed(recent):
            if impact.repeats is not None:
                later.setdefault(impact.repeats, []).extend(impact.articles)

        full = {article.link: article for article in known if article.link}
        untold, found = [], self._untold()
        for impact in found:
            if _key(impact) in self._told:
                continue
            reports = [*impact.articles, *later.get(impact.id, [])]
            once = {a.link or str(id(a)): full.get(a.link, a) for a in reports}
            untold.append(replace(impact, articles=list(once.values())))

        links = {a.link for i in [*recent, *found] for a in i.articles if a.link}
        return untold, links

    def _untold(self) -> list[Impact]:
        """The impacts not told yet on any stake set, ended or not, oldest first."""
        names = stake_names(self._config)
        untold = [
            i for i in self._store.untold_impacts() if i.stake.casefold() in names
        ]
        # What this run found but did not record, in a dry run or after a
        # failure, is known only here.
        unrecorded = [
            i for i in self.findings.impacts if i.id is None and i.repeats is None
        ]
        replaced = {i.replaces for i in unrecorded}
        return [i for i in untold if i.id not in replaced] + unrecorded

    def _choose(
        self, articles: list[NewsArticle], waiting: dict[str, ImpactCheck]
    ) -> list[NewsArticle]:
        """What to judge: those left waiting, then the marked, best score first."""
        watched = {stake.name.casefold() for stake in self.stakes}
        chosen = [
            check.article
            for check in waiting.values()
            if check.article is not None
            and any(name.casefold() in watched for name in check.stakes)
        ]
        marked = sorted(
            (a for a in articles if a.stakes), key=lambda a: -a.relevance_score
        )
        # Not every link waiting: one kept for a stake since renamed or removed
        # would otherwise be neither tried again nor judged for its new marks.
        done = self._store.judged_links([a.link for a in marked])
        done |= {article.link for article in chosen}
        for article in marked:
            if article.link and article.link in done:
                continue
            done.add(article.link)
            chosen.append(article)
        return chosen

    def _earlier(self, now: datetime) -> list[Impact]:
        """The recent impacts on the stakes watched, newest first, each once."""
        watched = {stake.name.casefold() for stake in self.stakes}
        recent = self._store.impacts_between(now - timedelta(days=EARLIER_DAYS), now)
        ids = {impact.id for impact in recent}
        return [
            impact
            for impact in recent
            if impact.stake.casefold() in watched and impact.repeats not in ids
        ]

    def _add_text(self, articles: list[NewsArticle]) -> None:
        add_substack_text(articles, self._config)
        if self._config.get("fetch_article_text"):
            add_article_text(articles, self._config)
        self.text_sought = {id(article) for article in articles}

    def _checks(
        self,
        chosen: list[NewsArticle],
        results: list[Impact],
        waiting: dict[str, ImpactCheck],
        now: datetime,
    ) -> list[ImpactCheck]:
        """What became of each article sent."""
        outcomes: dict[int, tuple[str, str]] = {}
        for result in results:
            aside = result.level == "none"
            for article in result.articles:
                outcomes.setdefault(
                    id(article),
                    ("aside", result.effect) if aside else ("impact", ""),
                )
        checks = []
        for article in chosen:
            outcome, reason = outcomes.get(id(article), ("pending", ""))
            since = waiting[article.link].checked_at if article.link in waiting else now
            if (
                outcome == "pending"
                and since is not None
                and now - since >= timedelta(days=RETRY_DAYS)
            ):
                outcome, reason = "aside", NOT_JUDGED
            checks.append(
                ImpactCheck(article.link, article.stakes, outcome, reason, article)
            )
        return checks

    def _log(self) -> None:
        found = self.findings
        direct = sum(1 for i in found.impacts if i.level == "direct")
        logger.info(
            "Impact: %d article(s) marked for a stake, %d judged: %d direct and "
            "%d possible impact(s), %d set aside",
            found.marked,
            found.judged,
            direct,
            len(found.impacts) - direct,
            found.near_misses,
        )
        if found.over_limit:
            logger.warning(
                "Impact: %d marked article(s) were over impact_max_per_run and not "
                "judged",
                found.over_limit,
            )
        if found.unjudged:
            logger.warning(
                "Impact: %d article(s) could not be judged; the next run tries again",
                found.unjudged,
            )
        if found.given_up:
            logger.warning(
                "Impact: %d article(s) could not be judged within %d days and are "
                "not tried again",
                found.given_up,
                RETRY_DAYS,
            )


def _key(impact: Impact) -> object:
    """What identifies *impact* in one run; one not recorded has no id."""
    return impact.id if impact.id is not None else (impact.stake, impact.effect)


def _fitting(impacts: list[Impact]) -> list[Impact]:
    """As many of *impacts* as one message has room for, grouped by stake."""
    chosen: list[Impact] = []
    room = MESSAGE_BYTES
    for impact in impacts:
        room -= _size(impact)
        if chosen and room < 0:
            break
        chosen.append(impact)
    stakes = list(dict.fromkeys(i.stake for i in chosen))
    chosen.sort(key=lambda i: stakes.index(i.stake))
    return chosen


def _size(impact: Impact) -> int:
    """About how many bytes *impact* takes in Teams, its markup included."""
    shown = shown_reports(impact.articles)
    texts = [impact.effect, impact.quote]
    return len(json.dumps(texts)) + 350 + sum(report_size(a) for a in shown)

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Accountable silence: what was checked, said in every digest (ADR-0036).

A reader who relies on being told also relies on not being told, so silence has
to mean that Daily Scout looked. Each run with stakes records what it looked at,
and each digest or note says it for every run since the last one. Every figure
is counted here; none is written by a model.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from typing import TYPE_CHECKING

from .models import Coverage, NewsArticle, SourceCheck
from .store.base import ArticleStore, StoreError

if TYPE_CHECKING:
    from .impact import Findings

logger = logging.getLogger(__name__)

#: Most sources named as not answering, and the longest name shown.
MAX_NAMED = 5
MAX_NAME = 80


class Look:
    """What one run looked at, and what those since the last digest did.

    Attributes:
        this: The record of this run, complete once :meth:`saw` was called.
    """

    def __init__(
        self,
        store: ArticleStore,
        now: datetime,
        last_delivery: datetime | None,
        record: bool = True,
    ) -> None:
        """*record* is false in a dry run, which stores nothing."""
        self.this = Coverage(at=now)
        self._now = now
        self._last = last_delivery
        self._store = store
        self._record = record

    def fetched(self, articles: list[NewsArticle], checks: list[SourceCheck]) -> None:
        """Count what the sources answered."""
        self.this.sources = checks
        self.this.articles_read = len(articles)

    def saw(self, new: list[NewsArticle], found: "Findings") -> bool:
        """Count what became of the *new* articles, and keep the record.

        Returns ``False`` when it could not be kept.
        """
        this = self.this
        this.articles_new = len(new)
        this.articles_scored = sum(1 for a in new if a.category is not None)
        this.articles_unscored = this.articles_new - this.articles_scored
        this.marked, this.judged = found.marked, found.judged
        this.over_limit, this.unjudged = found.over_limit, found.unjudged
        this.near_misses = found.near_misses
        this.direct = sum(1 for i in found.impacts if i.level == "direct")
        this.possible = len(found.impacts) - this.direct
        logger.info(
            "Looked at %d new article(s) from %d of %d source(s)",
            this.articles_new,
            sum(1 for s in this.sources if s.answered),
            len(this.sources),
        )
        if not self._record:
            return True
        try:
            self._store.record_coverage(this)
        except StoreError as exc:
            logger.error("%s", exc)
            return False
        return True

    @property
    def blind(self) -> str | None:
        """Why this run could not look, or ``None`` when it did."""
        return _blind([self.this])

    def statement(self) -> str:
        """What was checked since the last digest or note, this run included."""
        runs, since = self._period()
        return _statement(runs, since)

    def note(self, day: date) -> tuple[str, str, bool]:
        """What to send when a digest is due and there is nothing to put in it.

        Returns its heading, its text, and whether it reports a quiet period.
        It does only if Daily Scout looked (``@AC-coverage-3``).
        """
        runs, since = self._period()
        when = f"{day.day} {day:%B %Y}"
        if why := _blind(runs):
            text = f"Daily Scout could not check what affects your stakes: {why}."
            heading = f"Daily Scout could not check — {when}"
            return heading, f"{text}\n{_statement(runs, since)}", False
        start = self._last or datetime.min.replace(tzinfo=timezone.utc)
        if told := self._store.told_since(start, "alert"):
            text = (
                f"Nothing else to report. You were alerted to {_count(told, 'impact')} "
                "since the last digest."
            )
        else:
            text = "Nothing affected your stakes, and there is no other news for you."
        heading = f"Daily Scout: nothing new — {when}"
        return heading, f"{text}\n{_statement(runs, since)}", True

    def _period(self) -> tuple[list[Coverage], datetime | None]:
        """The runs since the last digest, and since when they are complete.

        The start is the last digest only if runs were already being recorded
        then. Otherwise it is the first record: nothing is claimed for a time
        nobody kept.
        """
        start = self._last or datetime.min.replace(tzinfo=timezone.utc)
        earlier = [
            c
            for c in self._store.coverage_between(start, self._now)
            if self._last is None or c.at is None or c.at > self._last
        ]
        runs = [*earlier, self.this]
        if self._last is not None:
            day = timedelta(days=1)
            tick = timedelta(microseconds=1)
            if self._store.coverage_between(self._last - day, self._last + tick):
                return runs, self._last
        return runs, runs[0].at if earlier else None


def _answered(runs: list[Coverage]) -> dict[str, bool]:
    """Each source asked, and whether it answered in any of *runs*."""
    answered: dict[str, bool] = {}
    for run in runs:
        for source in run.sources:
            answered[source.name] = answered.get(source.name, False) or source.answered
    return answered


def _blind(runs: list[Coverage]) -> str | None:
    """Why *runs* cannot vouch for a quiet period, or ``None`` when they can."""
    answered = _answered(runs)
    if not any(answered.values()):
        if len(answered) == 1:
            return "its only source did not answer"
        return f"none of its {len(answered)} sources answered"
    new = sum(run.articles_new for run in runs)
    if new and not sum(run.articles_scored for run in runs):
        return f"the model could not score any of {_count(new, 'new article')}"
    return None


def checked_between(
    store: ArticleStore, start: datetime, end: datetime, hint: bool = True
) -> str:
    """The statement for the runs in ``[start, end)``.

    *hint* says how to read the near misses, for a text that does not list them.
    """
    runs = store.coverage_between(start, end)
    if not runs:
        return "No run with stakes was recorded in this period."
    recorded = store.coverage_between(start - timedelta(days=1), start)
    return _statement(runs, start if recorded else runs[0].at, hint)


def _statement(runs: list[Coverage], since: datetime | None, hint: bool = True) -> str:
    answered = _answered(runs)
    start = f" since {since.day} {since:%B, %H:%M} UTC" if since else ""
    said = [
        f"Checked{start}: {_count(sum(r.articles_new for r in runs), 'new article')} "
        f"from {sum(answered.values())} of {_count(len(answered), 'source')}, "
        f"in {_count(len(runs), 'run')}."
    ]
    if near := sum(r.near_misses for r in runs):
        how = "; to read them: dailyscout impact --near-misses" if hint else ""
        said.append(f"{near:,} came close to a stake{how}.")
    unscored = sum(r.articles_unscored for r in runs)
    unjudged = sum(r.over_limit + r.unjudged for r in runs)
    left = [
        f"{n:,} could not be {what}"
        for n, what in ((unscored, "scored"), (unjudged, "judged for your stakes"))
        if n
    ]
    if left:
        said.append(f"{' and '.join(left)} by the run that read them.")
    if silent := [name for name, ever in answered.items() if not ever]:
        named = ", ".join(" ".join(n.split())[:MAX_NAME] for n in silent[:MAX_NAMED])
        more = len(silent) - MAX_NAMED
        said.append(
            f"Did not answer: {named}{f' and {more} more' if more > 0 else ''}."
        )
    return " ".join(said)


def _count(number: int, noun: str) -> str:
    return f"{number:,} {noun}{'' if number == 1 else 's'}"

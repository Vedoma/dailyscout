# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Not paying twice for an article the reader has no use for (ADR-0035).

An irrelevant article is neither delivered nor collected, so while it stays
within ``hours_back`` every run would score it again. Runs that are meant to be
frequent remember it instead, with a fingerprint of what it was judged by: when
the profile, a stake, the model or the threshold changes, it is scored afresh.
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import astuple
from typing import Any

from .models import NewsArticle
from .profile import resolve_profile
from .schedule import schedule_of
from .stakes import resolve_stakes
from .store.base import ArticleStore, StoreError

logger = logging.getLogger(__name__)

#: Kept in place of a fingerprint for an article that will be scored again: one
#: the model did not score or judge, or that had no room. So the statement of
#: what was checked counts it once (ADR-0036).
SEEN = "seen"


class ScoredBefore:
    """What earlier runs scored as irrelevant, judged by the same things.

    Attributes:
        seen: Which of the articles left by :meth:`drop` an earlier run had too.
    """

    def __init__(self, config: dict[str, Any], store: ArticleStore) -> None:
        self.seen: set[str] = set()
        self._stakes = bool(config.get("stakes"))
        self._active = self._stakes or schedule_of(config) == "once-daily"
        self._minimum: int = config.get("min_relevance_score", 5)
        self._fingerprint = fingerprint(config)
        self._store = store

    def drop(self, articles: list[NewsArticle]) -> list[NewsArticle]:
        """*articles* without those an earlier run scored as irrelevant."""
        if not self._active or not articles:
            return articles
        known = self._store.scored_links([a.link for a in articles], self._fingerprint)
        left = [a for a in articles if a.link not in known]
        if len(left) != len(articles):
            logger.info(
                "Skipping %d article(s) already scored as irrelevant",
                len(articles) - len(left),
            )
        if self._stakes:
            self.seen = self._store.scored_links([a.link for a in left], SEEN)
        return left

    def remember(self, articles: list[NewsArticle]) -> None:
        """Keep which of *articles* need no more scoring.

        Those the model scored and the reader has no use for. One marked for a
        stake counts only once it has been judged, and one the model did not
        score never does. Failing to keep them costs a few tokens, not the run.
        """
        if not self._active:
            return
        irrelevant = [
            a
            for a in articles
            if a.category is not None
            and (a.category == "Skip" or a.relevance_score < self._minimum)
        ]
        marked = [a.link for a in irrelevant if a.stakes]
        judged = self._store.judged_links(marked) if marked else set()
        links = [a.link for a in irrelevant if not a.stakes or a.link in judged]
        others = [a.link for a in articles if a.link not in links]
        try:
            if links:
                self._store.remember_scored(links, self._fingerprint)
            if self._stakes and others:
                self._store.remember_scored(others, SEEN)
        except StoreError as exc:
            logger.warning("%s", exc)


def fingerprint(config: dict[str, Any]) -> str:
    """A digest of all that decides whether an article is relevant.

    A hash, so that the store never holds the profile or the stakes themselves.
    """
    judged_by = {
        "profile": resolve_profile(config)[0],
        "stakes": [astuple(stake) for stake in resolve_stakes(config)[0]],
        "model": [
            config.get("llm_provider"),
            config.get("model_filter", config.get("model")),
        ],
        "minimum": config.get("min_relevance_score", 5),
    }
    text = json.dumps(judged_by, sort_keys=True, default=str)
    return hashlib.sha256(text.encode()).hexdigest()

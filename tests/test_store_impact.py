# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Schema 8: impacts, coverage and scored links (TASK-110, ADR-0034 to ADR-0036)."""

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from src.dailyscout.models import (
    Coverage,
    Impact,
    ImpactCheck,
    NewsArticle,
    SourceCheck,
)
from src.dailyscout.store.base import ArticleStore, StoreError
from src.dailyscout.store.sqlite import SCHEMA_VERSION, SQLiteArticleStore

NOW = datetime(2026, 12, 25, 9, 0, tzinfo=timezone.utc)
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)
TABLES = ("impacts", "impact_articles", "impact_checks", "coverage", "scored_links")


def article(n: int, **over) -> NewsArticle:
    values = {
        "title": f"Title {n}",
        "link": f"https://example.org/{n}",
        "description": f"Snippet {n}",
        "published": "2026-12-24",
        "source": "Example News",
        "region": "EMEA",
        "relevance_score": 2,
        "text": f"Full text {n}",
    }
    return NewsArticle(**{**values, **over})


def impact(n: int = 1, **over) -> Impact:
    values = {
        "stake": "Clinic app",
        "level": "direct",
        "effect": f"Effect {n}",
        "articles": [article(n)],
        "quote": f"A sentence from article {n}.",
        "confirmed": True,
    }
    return Impact(**{**values, **over})


@pytest.fixture
def store(tmp_path):
    opened = SQLiteArticleStore(str(tmp_path / "articles.db"))
    opened.open({})
    yield opened
    opened.close()


def count(store: SQLiteArticleStore, table: str) -> int:
    row = store._require_connection().execute(f"SELECT COUNT(*) FROM {table}")
    return row.fetchone()[0]


class TestImpacts:
    def test_an_impact_is_read_back_as_recorded(self, store) -> None:
        both = impact(articles=[article(1), article(2)])
        [recorded] = store.record_impacts([both], [], at=NOW)
        [found] = store.impacts_between(NOW, NOW + HOUR)
        assert found.id == recorded.id and found.found_at == recorded.found_at == NOW
        assert (found.stake, found.level, found.effect) == (
            "Clinic app",
            "direct",
            "Effect 1",
        )
        assert found.quote == both.quote and found.confirmed
        assert [(a.link, a.title, a.source, a.published) for a in found.articles] == [
            (a.link, a.title, a.source, a.published) for a in both.articles
        ]
        assert found.told_at is None and found.told_by is None

    def test_an_unconfirmed_impact_keeps_no_quote(self, store) -> None:
        store.record_impacts([impact(quote=None, confirmed=False)], [], at=NOW)
        [found] = store.impacts_between(NOW, NOW + HOUR)
        assert found.quote is None and not found.confirmed

    def test_the_window_is_half_open_and_newest_comes_first(self, store) -> None:
        for n in range(3):
            store.record_impacts([impact(n)], [], at=NOW + n * HOUR)
        found = store.impacts_between(NOW, NOW + 2 * HOUR)
        assert [i.effect for i in found] == ["Effect 1", "Effect 0"]

    def test_a_stake_is_found_ignoring_case_beyond_ascii(self, store) -> None:
        store.record_impacts([impact(stake="Żłobek"), impact(2)], [], at=NOW)
        [found] = store.impacts_between(NOW, NOW + HOUR, stake="żŁOBEK")
        assert found.stake == "Żłobek"

    def test_an_unknown_level_is_refused_and_nothing_is_kept(self, store) -> None:
        check = ImpactCheck(link="https://example.org/1", stakes=[], outcome="impact")
        with pytest.raises(StoreError, match="Could not record impacts"):
            store.record_impacts([impact(1), impact(2, level="huge")], [check], at=NOW)
        assert [count(store, t) for t in TABLES] == [0] * 5


class TestTold:
    def test_an_impact_is_untold_until_recorded_as_told(self, store) -> None:
        first, second = store.record_impacts([impact(1), impact(2)], [], at=NOW)
        assert [i.id for i in store.untold_impacts()] == [first.id, second.id]
        store.record_told([first.id], "alert", first.articles, at=NOW + HOUR)
        assert [i.id for i in store.untold_impacts()] == [second.id]
        told = store.impacts_between(NOW, NOW + HOUR)[-1]
        assert (told.told_at, told.told_by) == (NOW + HOUR, "alert")

    def test_telling_again_does_not_change_the_record(self, store) -> None:
        [one] = store.record_impacts([impact()], [], at=NOW)
        store.record_told([one.id], "alert", [], at=NOW)
        store.record_told([one.id], "digest", [], at=NOW + DAY)
        [found] = store.impacts_between(NOW, NOW + HOUR)
        assert (found.told_at, found.told_by) == (NOW, "alert")

    def test_an_alert_delivers_its_articles_but_is_not_a_digest(self, store) -> None:
        [one] = store.record_impacts([impact()], [], at=NOW)
        store.record_told([one.id], "alert", one.articles, at=NOW)
        assert store.has_delivered("https://example.org/1")
        assert store.last_delivery_at() is None

    def test_only_alerts_in_the_window_count_towards_the_limit(self, store) -> None:
        ids = [i.id for i in store.record_impacts([impact(n) for n in range(3)], [])]
        store.record_told(ids[:1], "alert", [], at=NOW - 25 * HOUR)
        store.record_told(ids[1:2], "alert", [], at=NOW - 23 * HOUR)
        store.record_told(ids[2:], "digest", [], at=NOW - HOUR)
        assert store.told_since(NOW - DAY) == 1
        assert store.told_since(NOW - DAY, by="digest") == 1

    def test_a_repeat_stays_a_repeat_after_the_original_is_pruned(self, store) -> None:
        [old] = store.record_impacts([impact(1)], [], at=NOW - 40 * DAY)
        store.record_told([old.id], "alert", [], at=NOW - 40 * DAY)
        store.record_impacts([impact(2, repeats=old.id)], [], at=NOW)
        store.prune(NOW - 30 * DAY)
        [left] = store.impacts_between(NOW - 50 * DAY, NOW + HOUR)
        assert left.repeats == old.id
        assert store.untold_impacts() == []


class TestChecks:
    def test_a_pending_article_comes_back_whole(self, store) -> None:
        waiting = article(1, reasoning="why", category="Tech")
        store.record_impacts(
            [], [ImpactCheck(waiting.link, ["Clinic app"], "pending", article=waiting)]
        )
        [pending] = store.pending_checks()
        assert pending.article == waiting and pending.stakes == ["Clinic app"]
        assert store.judged_links([waiting.link]) == set()

    def test_judging_replaces_the_wait_and_drops_the_article(self, store) -> None:
        one = article(1)
        store.record_impacts([], [ImpactCheck(one.link, ["A"], "pending", article=one)])
        aside = ImpactCheck(one.link, ["A"], "aside", "Another country", one)
        store.record_impacts([], [aside], at=NOW)
        assert store.pending_checks() == []
        [near] = store.checks_between(NOW, NOW + HOUR, "aside")
        assert near.reason == "Another country" and near.checked_at == NOW
        assert near.article.title == "Title 1" and near.article.text is None
        assert store.judged_links([one.link, "https://example.org/9"]) == {one.link}
        kept = store._require_connection().execute("SELECT article FROM impact_checks")
        assert kept.fetchone()[0] is None

    def test_an_article_without_a_link_is_not_recorded(self, store) -> None:
        store.record_impacts([], [ImpactCheck("", ["A"], "aside", "No")])
        assert count(store, "impact_checks") == 0

    def test_an_unknown_outcome_is_an_error(self, store) -> None:
        with pytest.raises(ValueError, match="Unknown outcome"):
            store.checks_between(NOW, NOW + HOUR, "maybe")

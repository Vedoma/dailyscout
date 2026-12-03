# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Collected articles and the delivery log (TASK-056, ADR-0025).

The store half of @AC-schedule-2 … @AC-schedule-8: what is collected, what a
period holds, and when the last delivery was. A real SQLite file throughout.
"""

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from src.dailyscout.models import NewsArticle
from src.dailyscout.store.base import ArticleStore
from src.dailyscout.store.sqlite import SCHEMA_VERSION, SQLiteArticleStore

T0 = datetime(2026, 11, 30, 6, 0, tzinfo=timezone.utc)


def _article(n: int, score: int = 5) -> NewsArticle:
    return NewsArticle(
        title=f"Story {n}",
        link=f"https://ex.com/{n}",
        description=f"About {n}",
        published="",
        source="Wire",
        region="EMEA",
        relevance_score=score,
        category="Tech",
        reasoning=f"Reason {n}",
        summary=f"Summary {n}",
    )


@pytest.fixture()
def store(tmp_path):
    store = SQLiteArticleStore(path=str(tmp_path / "articles.db"))
    store.open({})
    yield store
    store.close()


class TestCollecting:
    def test_the_store_supports_collection(self, store) -> None:
        assert store.supports_collection()

    def test_collected_articles_are_kept_with_their_fields(self, store) -> None:
        store.record_collection([_article(1, score=8)], at=T0)

        [article] = store.collected_since(T0 - timedelta(seconds=1))
        assert article == _article(1, score=8)
        assert store.has_collected("https://ex.com/1")
        assert not store.has_collected("https://ex.com/2")
        assert not store.has_collected("")

    def test_nothing_to_collect_records_nothing(self, store) -> None:
        store.record_collection([], at=T0)

        assert store.collected_between(T0 - timedelta(days=1), T0 + timedelta(days=1)) == []

    def test_collecting_is_not_delivering(self, store) -> None:
        """@AC-schedule-2."""
        store.record_collection([_article(1)], at=T0)

        assert not store.has_delivered("https://ex.com/1")
        assert store.last_delivery_at() is None


class TestPeriod:
    def test_a_period_is_what_was_collected_after_the_last_delivery(self, store) -> None:
        store.record_collection([_article(1)], at=T0)
        store.record_empty_delivery(at=T0 + timedelta(hours=1))
        store.record_collection([_article(2)], at=T0 + timedelta(hours=2))

        since = store.last_delivery_at()
        assert [a.link for a in store.collected_since(since)] == ["https://ex.com/2"]

    def test_highest_score_first_then_earliest_then_link(self, store) -> None:
        store.record_collection([_article(3, 6), _article(2, 6)], at=T0)
        store.record_collection([_article(1, 6), _article(4, 9)], at=T0 - timedelta(hours=1))

        links = [a.link.rsplit("/", 1)[1] for a in store.collected_since(T0 - timedelta(days=1))]

        assert links == ["4", "1", "2", "3"]

    def test_a_delivered_article_leaves_the_period(self, store) -> None:
        """@AC-schedule-6: what was delivered is never offered again."""
        store.record_collection([_article(1), _article(2)], at=T0)
        store.record_delivery([_article(1)])

        assert [a.link for a in store.collected_since(T0 - timedelta(days=1))] == [
            "https://ex.com/2"
        ]

    def test_one_article_per_link(self, store) -> None:
        store.record_collection([_article(1)], at=T0)
        store.record_collection([_article(1, score=9)], at=T0 + timedelta(hours=1))

        assert len(store.collected_since(T0 - timedelta(days=1))) == 1

    def test_collected_between_includes_delivered_ones(self, store) -> None:
        store.record_collection([_article(1), _article(2)], at=T0)
        store.record_delivery([_article(1)])

        found = store.collected_between(T0, T0 + timedelta(seconds=1))

        assert {a.link for a in found} == {"https://ex.com/1", "https://ex.com/2"}
        assert store.collected_between(T0 + timedelta(seconds=1), T0 + timedelta(days=1)) == []

    def test_times_in_another_zone_compare_correctly(self, store) -> None:
        warsaw = timezone(timedelta(hours=1))
        store.record_collection([_article(1)], at=T0.astimezone(warsaw))

        assert store.collected_since(T0 - timedelta(minutes=1))
        assert not store.collected_since(T0 + timedelta(minutes=1))


class TestDeliveries:
    def test_a_delivery_and_an_empty_one_are_both_the_last(self, store) -> None:
        """@AC-schedule-8: an empty period is closed by an empty delivery."""
        store.record_delivery([_article(1)])
        delivered = store.last_delivery_at()
        assert delivered is not None

        later = delivered + timedelta(days=7)
        store.record_empty_delivery(at=later)

        assert store.last_delivery_at() == later

    def test_pruning_keeps_the_latest_delivery(self, store) -> None:
        store.record_empty_delivery(at=T0 - timedelta(days=400))
        store.record_empty_delivery(at=T0 - timedelta(days=300))

        store.prune(T0 - timedelta(days=30))

        assert store.last_delivery_at() == T0 - timedelta(days=300)
        rows = store._require_connection().execute("SELECT COUNT(*) FROM deliveries")
        assert rows.fetchone()[0] == 1

    def test_pruning_removes_old_collected_articles(self, store) -> None:
        store.record_collection([_article(1)], at=T0 - timedelta(days=400))
        store.record_collection([_article(2)], at=T0)

        removed = store.prune(T0 - timedelta(days=365))

        assert removed == 1
        assert not store.has_collected("https://ex.com/1")
        assert store.has_collected("https://ex.com/2")


_V2 = """
CREATE TABLE schema_version (version INTEGER NOT NULL);
CREATE TABLE runs (id INTEGER PRIMARY KEY AUTOINCREMENT, delivered_at TEXT NOT NULL);
CREATE TABLE delivered_articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    link TEXT NOT NULL, title TEXT NOT NULL, description TEXT, published TEXT,
    source TEXT, region TEXT, relevance_score INTEGER, category TEXT,
    reasoning TEXT, summary TEXT, delivered_at TEXT NOT NULL
);
INSERT INTO schema_version VALUES (2);
INSERT INTO runs (delivered_at) VALUES ('2026-10-01T08:00:00+00:00');
INSERT INTO runs (delivered_at) VALUES ('2026-10-02T08:00:00+00:00');
INSERT INTO delivered_articles (run_id, link, title, delivered_at)
VALUES (1, 'https://ex.com/a', 'A', '2026-10-01T08:00:00+00:00'),
       (2, 'https://ex.com/b', 'B', '2026-10-02T08:00:00+00:00'),
       (2, 'https://ex.com/c', 'C', '2026-10-02T08:00:00+00:00');
"""


class TestMigration:
    def test_a_version_two_store_migrates_and_keeps_its_last_delivery(self, tmp_path) -> None:
        path = tmp_path / "old.db"
        connection = sqlite3.connect(path)
        connection.executescript(_V2)
        connection.close()

        store = SQLiteArticleStore(path=str(path))
        store.open({})

        assert SCHEMA_VERSION == 3
        version = store._require_connection().execute("SELECT version FROM schema_version")
        assert version.fetchone()[0] == 3
        assert store.last_delivery_at() == datetime(2026, 10, 2, 8, tzinfo=timezone.utc)
        counts = store._require_connection().execute(
            "SELECT articles FROM deliveries ORDER BY id"
        )
        assert [row[0] for row in counts] == [1, 2]
        assert store.has_delivered("https://ex.com/c")
        store.close()

    def test_migrating_twice_backfills_once(self, tmp_path) -> None:
        path = tmp_path / "old.db"
        connection = sqlite3.connect(path)
        connection.executescript(_V2)
        connection.close()

        for _ in range(2):
            store = SQLiteArticleStore(path=str(path))
            store.open({})
            store.close()

        store = SQLiteArticleStore(path=str(path))
        store.open({})
        rows = store._require_connection().execute("SELECT COUNT(*) FROM deliveries")
        assert rows.fetchone()[0] == 2
        store.close()

    def test_a_new_store_has_no_delivery(self, store) -> None:
        assert store.last_delivery_at() is None


class TestThirdPartyStore:
    """@AC-schedule-10: the interface is additive."""

    class Minimal(ArticleStore):
        def open(self, config):
            pass

        def has_delivered(self, link):
            return False

        def record_delivery(self, articles):
            pass

        def delivered_between(self, start, end):
            return []

        def prune(self, older_than):
            return 0

        def close(self):
            pass

    def test_it_does_not_support_collection(self) -> None:
        assert not self.Minimal().supports_collection()

    @pytest.mark.parametrize(
        ("method", "args"),
        [
            ("record_collection", ([],)),
            ("has_collected", ("x",)),
            ("collected_since", (T0,)),
            ("collected_between", (T0, T0)),
            ("last_delivery_at", ()),
            ("record_empty_delivery", ()),
        ],
    )
    def test_each_method_names_the_store(self, method, args) -> None:
        with pytest.raises(NotImplementedError, match="Minimal does not support collecting"):
            getattr(self.Minimal(), method)(*args)

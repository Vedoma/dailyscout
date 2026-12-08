# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The knowledge-base half of the store (TASK-039, ADR-0023 What is stored)."""

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from src.dailyscout.models import NewsArticle
from src.dailyscout.store.base import ArticleStore, KBMention, StoreError
from src.dailyscout.store.sqlite import SCHEMA_VERSION, SQLiteArticleStore

# The version-1 schema as v0.4.0 shipped it, to migrate from.
_V1 = """
CREATE TABLE schema_version (version INTEGER NOT NULL);
CREATE TABLE runs (id INTEGER PRIMARY KEY AUTOINCREMENT, delivered_at TEXT NOT NULL);
CREATE TABLE delivered_articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    link TEXT NOT NULL, title TEXT NOT NULL, description TEXT, published TEXT,
    source TEXT, region TEXT, relevance_score INTEGER, category TEXT,
    reasoning TEXT, summary TEXT, delivered_at TEXT NOT NULL
);
INSERT INTO schema_version VALUES (1);
INSERT INTO runs (delivered_at) VALUES ('2026-10-01T08:00:00+00:00');
INSERT INTO delivered_articles (run_id, link, title, delivered_at)
VALUES (1, 'https://ex.com/old', 'Old story', '2026-10-01T08:00:00+00:00');
"""


def _article(name: str) -> NewsArticle:
    return NewsArticle(
        title=name.title(),
        link=f"https://ex.com/{name}",
        description="",
        published="2026-10-01",
        source="Wire",
        region="EMEA",
        summary=f"Summary of {name}",
        reasoning=f"Why {name}",
    )


@pytest.fixture()
def store(tmp_path):
    store = SQLiteArticleStore(path=str(tmp_path / "articles.db"))
    store.open({})
    yield store
    store.close()


def _deliver_at(store, names: list[str], when: datetime) -> None:
    store.record_delivery([_article(n) for n in names])
    connection = store._require_connection()
    connection.executemany(
        "UPDATE delivered_articles SET delivered_at = ? WHERE link = ?",
        [(when.isoformat(), f"https://ex.com/{n}") for n in names],
    )
    connection.commit()


T0 = datetime(2026, 10, 1, 8, tzinfo=timezone.utc)


class TestMigration:
    def test_a_version_one_store_is_migrated_in_place(self, tmp_path) -> None:
        path = tmp_path / "articles.db"
        with sqlite3.connect(path) as raw:
            raw.executescript(_V1)

        store = SQLiteArticleStore(path=str(path))
        store.open({})

        version = store._require_connection().execute(
            "SELECT version FROM schema_version"
        ).fetchall()
        assert [tuple(r) for r in version] == [(SCHEMA_VERSION,)]
        assert store.has_delivered("https://ex.com/old")
        assert [p.article.title for p in store.kb_pending(10)] == ["Old story"]
        store.close()

    def test_a_new_store_is_created_at_version_two(self, store) -> None:
        tables = {
            row[0]
            for row in store._require_connection().execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert {"kb_builds", "kb_citations", "kb_extracted", "kb_mentions"} <= tables

    def test_a_newer_version_is_still_refused(self, store, tmp_path) -> None:
        store._require_connection().execute(
            "UPDATE schema_version SET version = ?", (SCHEMA_VERSION + 1,)
        )
        store._require_connection().commit()
        store.close()

        with pytest.raises(StoreError, match="schema version"):
            SQLiteArticleStore(path=str(tmp_path / "articles.db")).open({})


class TestPending:
    def test_oldest_delivery_first_and_bounded(self, store) -> None:
        _deliver_at(store, ["c"], T0 + timedelta(days=2))
        _deliver_at(store, ["a"], T0)
        _deliver_at(store, ["b"], T0 + timedelta(days=1))

        pending = store.kb_pending(2)

        assert [p.article.link for p in pending] == [
            "https://ex.com/a",
            "https://ex.com/b",
        ]
        assert pending[0].delivered_at == T0.isoformat()
        assert pending[0].article.summary == "Summary of a"
        assert pending[0].article.reasoning == "Why a"
        assert store.kb_pending_count() == 3

    def test_a_link_delivered_twice_is_pending_once(self, store) -> None:
        _deliver_at(store, ["a"], T0)
        store.record_delivery([_article("a")])

        assert len(store.kb_pending(10)) == 1
        assert store.kb_pending_count() == 1

    def test_articles_without_a_link_are_never_pending(self, store) -> None:
        store.record_delivery([NewsArticle(
            title="No link", link="", description="", published="", source="", region=""
        )])
        assert store.kb_pending(10) == []
        assert store.kb_pending_count() == 0


class TestRecordBuild:
    """@AC-kb-7: an article reaches the model once, even with no mentions."""

    def test_extracted_articles_are_no_longer_pending(self, store) -> None:
        _deliver_at(store, ["a", "b", "c"], T0)
        batch = store.kb_pending(2)

        build_id = store.kb_record_build(
            "2026-11-30T09:00:00+00:00",
            batch,
            [KBMention(batch[0].article.link, "organisation", "Acme", "Acme grew.")],
        )

        assert build_id == 1
        assert [p.article.link for p in store.kb_pending(10)] == ["https://ex.com/c"]
        assert store.kb_pending_count() == 1

    def test_the_snapshot_holds_citations_mentions_and_builds(self, store) -> None:
        _deliver_at(store, ["a", "b"], T0)
        batch = store.kb_pending(10)
        store.kb_record_build(
            "2026-11-30T09:00:00+00:00",
            batch,
            [
                KBMention("https://ex.com/b", "theme", "payments"),
                KBMention("https://ex.com/a", "organisation", "Acme", "Acme grew."),
            ],
        )

        snapshot = store.kb_snapshot()

        assert [c.link for c in snapshot.citations] == [
            "https://ex.com/a",
            "https://ex.com/b",
        ]
        assert snapshot.citations[0].title == "A"
        assert snapshot.citations[0].source == "Wire"
        assert snapshot.citations[0].published == "2026-10-01"
        assert snapshot.citations[0].delivered_at == T0.isoformat()
        assert [c.build_id for c in snapshot.citations] == [1, 1]
        assert [(m.link, m.kind, m.name, m.statement, m.build_id) for m in snapshot.mentions] == [
            ("https://ex.com/a", "organisation", "Acme", "Acme grew.", 1),
            ("https://ex.com/b", "theme", "payments", "", 1),
        ]
        assert [(b.id, b.finished_at) for b in snapshot.builds] == [
            (1, "2026-11-30T09:00:00+00:00")
        ]

    def test_build_ids_increase_and_mentions_keep_theirs(self, store) -> None:
        _deliver_at(store, ["a"], T0)
        store.kb_record_build("t1", store.kb_pending(10), [
            KBMention("https://ex.com/a", "organisation", "Acme", "first"),
        ])
        _deliver_at(store, ["b"], T0 + timedelta(days=1))
        second = store.kb_record_build("t2", store.kb_pending(10), [
            KBMention("https://ex.com/b", "organisation", "Acme", "second"),
        ])

        assert second == 2
        assert [m.build_id for m in store.kb_snapshot().mentions] == [1, 2]

    def test_a_repeated_mention_is_stored_once(self, store) -> None:
        _deliver_at(store, ["a"], T0)
        mention = KBMention("https://ex.com/a", "organisation", "Acme", "x")
        store.kb_record_build("t", store.kb_pending(10), [mention, mention])
        assert len(store.kb_snapshot().mentions) == 1

    def test_an_empty_build_records_nothing(self, store) -> None:
        assert store.kb_record_build("t", [], []) is None
        assert store.kb_snapshot().builds == []

    def test_a_failed_build_records_nothing(self, store) -> None:
        _deliver_at(store, ["a"], T0)
        bad = KBMention("https://ex.com/a", "person", "Ada", "not a kind")

        with pytest.raises(StoreError, match="knowledge-base build"):
            store.kb_record_build("t", store.kb_pending(10), [bad])

        assert store.kb_pending_count() == 1
        assert store.kb_snapshot().builds == []


class TestCitationsOutlivePruning:
    """@AC-kb-4."""

    def test_pruning_keeps_every_kb_row(self, store) -> None:
        _deliver_at(store, ["a"], T0)
        store.kb_record_build("t", store.kb_pending(10), [
            KBMention("https://ex.com/a", "organisation", "Acme", "Acme grew."),
        ])
        before = store.kb_snapshot()

        assert store.prune(T0 + timedelta(days=200)) == 1

        assert not store.has_delivered("https://ex.com/a")
        assert store.kb_snapshot() == before
        assert before.citations[0].title == "A"

    def test_a_pruned_article_is_not_pending_again(self, store) -> None:
        _deliver_at(store, ["a"], T0)
        store.kb_record_build("t", store.kb_pending(10), [])
        store.prune(T0 + timedelta(days=200))
        assert store.kb_pending_count() == 0


class _ThirdPartyStore(ArticleStore):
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


class TestThirdPartyStores:
    def test_a_store_without_kb_support_still_constructs(self) -> None:
        _ThirdPartyStore()

    @pytest.mark.parametrize(
        "call",
        [
            lambda s: s.kb_pending(1),
            lambda s: s.kb_pending_count(),
            lambda s: s.kb_record_build("t", [], []),
            lambda s: s.kb_snapshot(),
        ],
    )
    def test_kb_methods_raise_naming_the_store(self, call) -> None:
        with pytest.raises(NotImplementedError, match="_ThirdPartyStore does not support"):
            call(_ThirdPartyStore())

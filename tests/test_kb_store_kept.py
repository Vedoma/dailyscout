# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Kept articles, topics and places in the store (TASK-097, ADR-0031 What is stored).

@AC-kbinfo-3: a kept article never reaches a digest or a report. @AC-kbinfo-8: a
schema-6 store migrates in place, keeping every extraction. @AC-kbinfo-9: kept
articles are pruned like history, and citations stay.
"""

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from src.dailyscout.models import NewsArticle
from src.dailyscout.store.base import ArticleStore, KBMention
from src.dailyscout.store.sqlite import SCHEMA_VERSION, SQLiteArticleStore

T0 = datetime(2026, 10, 1, 8, tzinfo=timezone.utc)

# kb_mentions as schema 6 defined it, before topics and places.
_V6_MENTIONS = """
CREATE TABLE kb_mentions (
    link      TEXT    NOT NULL,
    kind      TEXT    NOT NULL CHECK (kind IN ('organisation', 'theme')),
    name      TEXT    NOT NULL,
    statement TEXT    NOT NULL,
    build_id  INTEGER NOT NULL REFERENCES kb_builds(id),
    UNIQUE (link, kind, name)
)
"""


def _article(name: str, region: str = "EMEA", summary: str | None = None) -> NewsArticle:
    return NewsArticle(
        title=name.title(),
        link=f"https://ex.com/{name}",
        description=f"Snippet of {name}",
        published="2026-10-01",
        source="Wire",
        region=region,
        relevance_score=7,
        category="Tech",
        reasoning=f"Why {name}",
        summary=summary,
    )


@pytest.fixture()
def store(tmp_path):
    store = SQLiteArticleStore(path=str(tmp_path / "articles.db"))
    store.open({})
    yield store
    store.close()


def _links(articles) -> list[str]:
    return [a.link for a in articles]


def _build(store, pending, mentions=()) -> int | None:
    return store.kb_record_build(T0.isoformat(), list(pending), list(mentions))


class TestKeeping:
    def test_a_kept_article_is_stored_without_a_summary(self, store) -> None:
        store.record_kept([_article("a", summary="ignored")], at=T0)

        row = store._require_connection().execute(
            "SELECT kept_only, summary, description FROM collected_articles"
        ).fetchone()
        assert tuple(row) == (1, None, "Snippet of a")

    def test_a_kept_article_is_never_in_a_period_or_a_report(self, store) -> None:
        """@AC-kbinfo-3."""
        store.record_kept([_article("a")], at=T0)

        assert store.collected_since(T0 - timedelta(days=1)) == []
        assert store.collected_between(T0 - timedelta(days=1), T0 + timedelta(days=1)) == []
        assert not store.has_collected("https://ex.com/a")
        assert not store.has_delivered("https://ex.com/a")

    def test_a_link_already_delivered_or_kept_is_not_kept_again(self, store) -> None:
        store.record_delivery([_article("a")])
        store.record_kept([_article("a"), _article("b")], at=T0)
        store.record_kept([_article("b")], at=T0 + timedelta(hours=1))

        rows = store._require_connection().execute(
            "SELECT link FROM collected_articles ORDER BY id"
        ).fetchall()
        assert [r[0] for r in rows] == ["https://ex.com/b"]

    def test_a_kept_link_collected_later_is_delivered_from_its_collected_copy(
        self, store
    ) -> None:
        """A reader who moves from daily to weekly still gets the article summarised."""
        store.record_kept([_article("a")], at=T0)
        store.record_collection([_article("a", summary="Weekly summary")], at=T0)

        period = store.collected_since(T0 - timedelta(days=1))
        assert [(a.link, a.summary) for a in period] == [
            ("https://ex.com/a", "Weekly summary")
        ]

    def test_kept_articles_are_pruned_and_citations_stay(self, store) -> None:
        """@AC-kbinfo-9."""
        store.record_kept([_article("old")], at=T0)
        _build(store, store.kb_pending(10, scope="kept"))

        store.prune(T0 + timedelta(days=1))

        count = store._require_connection().execute(
            "SELECT COUNT(*) FROM collected_articles"
        ).fetchone()[0]
        assert count == 0
        assert _links(store.kb_snapshot().citations) == ["https://ex.com/old"]


class TestPendingWithScope:
    def test_by_default_only_delivered_articles_are_pending(self, store) -> None:
        store.record_delivery([_article("d")])
        store.record_kept([_article("k")], at=T0)

        assert [p.article.link for p in store.kb_pending(10)] == ["https://ex.com/d"]
        assert store.kb_pending_count() == 1

    def test_kept_scope_merges_by_time_and_marks_what_was_delivered(self, store) -> None:
        store.record_kept([_article("k1")], at=T0)
        store.record_delivery([_article("d")])
        connection = store._require_connection()
        connection.execute(
            "UPDATE delivered_articles SET delivered_at = ?",
            ((T0 + timedelta(hours=1)).isoformat(),),
        )
        connection.commit()
        store.record_kept([_article("k2")], at=T0 + timedelta(hours=2))

        pending = store.kb_pending(10, scope="kept")

        assert [(p.article.link, p.delivered) for p in pending] == [
            ("https://ex.com/k1", False),
            ("https://ex.com/d", True),
            ("https://ex.com/k2", False),
        ]
        assert store.kb_pending_count(scope="kept") == 3
        assert len(store.kb_pending(2, scope="kept")) == 2

    def test_collected_and_delivered_copies_are_pending_once_as_delivered(
        self, store
    ) -> None:
        store.record_collection([_article("a", summary="S")], at=T0)
        store.record_delivery([_article("a", summary="S")])

        pending = store.kb_pending(10, scope="kept")

        assert [(p.article.link, p.delivered) for p in pending] == [
            ("https://ex.com/a", True)
        ]
        assert store.kb_pending_count(scope="kept") == 1


class TestCitations:
    def test_a_citation_keeps_its_region_and_whether_it_was_delivered(self, store) -> None:
        store.record_kept([_article("k", region="APAC")], at=T0)
        store.record_delivery([_article("d", region="US/NORAM")])
        _build(store, store.kb_pending(10, scope="kept"))

        cited = {c.link: (c.region, c.delivered) for c in store.kb_snapshot().citations}
        assert cited == {
            "https://ex.com/k": ("APAC", False),
            "https://ex.com/d": ("US/NORAM", True),
        }

    def test_a_kept_article_delivered_later_is_marked_delivered(self, store) -> None:
        store.record_kept([_article("k")], at=T0)
        _build(store, store.kb_pending(10, scope="kept"))
        store.record_delivery([_article("k")])

        assert store.kb_sync_delivered() == 1
        assert [c.delivered for c in store.kb_snapshot().citations] == [True]
        assert store.kb_sync_delivered() == 0

    def test_a_kept_article_reads_back_with_its_snippet_and_reason(self, store) -> None:
        store.record_kept([_article("k")], at=T0)

        assert store.kb_article_texts(["https://ex.com/k"]) == {
            "https://ex.com/k": ("Snippet of k", "Why k")
        }

    def test_topics_and_places_are_stored(self, store) -> None:
        store.record_delivery([_article("a")])
        mentions = [
            KBMention("https://ex.com/a", "topic", "point-of-care diagnostics", "A test."),
            KBMention("https://ex.com/a", "place", "Germany", "Approved there."),
        ]
        _build(store, store.kb_pending(10), mentions)

        kinds = sorted((m.kind, m.name) for m in store.kb_snapshot().mentions)
        assert kinds == [("place", "Germany"), ("topic", "point-of-care diagnostics")]

    def test_an_unknown_kind_is_still_refused(self, store) -> None:
        with pytest.raises(sqlite3.IntegrityError):
            store._require_connection().execute(
                "INSERT INTO kb_mentions VALUES ('l', 'person', 'n', 's', 1)"
            )


class TestMigrationFromSix:
    """@AC-kbinfo-8."""

    def _downgrade_to_six(self, path) -> None:
        with sqlite3.connect(path) as raw:
            raw.execute("ALTER TABLE kb_mentions RENAME TO kept_rows")
            raw.execute(_V6_MENTIONS)
            raw.execute("INSERT INTO kb_mentions SELECT * FROM kept_rows")
            raw.execute("DROP TABLE kept_rows")
            raw.execute("ALTER TABLE kb_citations DROP COLUMN region")
            raw.execute("ALTER TABLE kb_citations DROP COLUMN delivered")
            raw.execute("ALTER TABLE collected_articles DROP COLUMN kept_only")
            raw.execute("UPDATE schema_version SET version = 6")

    def test_a_version_six_store_keeps_its_extractions(self, tmp_path) -> None:
        path = tmp_path / "articles.db"
        store = SQLiteArticleStore(path=str(path))
        store.open({})
        store.record_delivery([_article("a")])
        _build(
            store,
            store.kb_pending(10),
            [KBMention("https://ex.com/a", "organisation", "Acme", "Acme did it.")],
        )
        store.close()
        self._downgrade_to_six(path)

        store = SQLiteArticleStore(path=str(path))
        store.open({})
        connection = store._require_connection()

        assert connection.execute("SELECT version FROM schema_version").fetchone()[0] == (
            SCHEMA_VERSION
        )
        snapshot = store.kb_snapshot()
        assert [(m.kind, m.name) for m in snapshot.mentions] == [("organisation", "Acme")]
        assert [(c.region, c.delivered) for c in snapshot.citations] == [("", True)]
        assert store.kb_pending(10) == []
        connection.execute(
            "INSERT INTO kb_mentions VALUES ('https://ex.com/a', 'topic', 't', 's', 1)"
        )
        store.record_kept([_article("b")], at=T0)
        store.close()


class TestThirdPartyStores:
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

    def test_keeping_is_unsupported_and_named(self) -> None:
        with pytest.raises(NotImplementedError, match="Minimal cannot keep"):
            self.Minimal().record_kept([_article("a")])

    def test_syncing_delivered_citations_does_nothing(self) -> None:
        assert self.Minimal().kb_sync_delivered() == 0

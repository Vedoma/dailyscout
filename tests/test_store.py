# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for the article store (ADR-0011, TASK-010 … TASK-012).

Derived from the acceptance scenarios in ``docs/spec/behavior/memory.feature``,
which were authored before this code existed (C5, C10).  Each class names the
``@AC-memory-*`` id it covers.
"""

from datetime import datetime, timedelta, timezone

import pytest

from src.dailyscout.models import NewsArticle
from src.dailyscout.store.base import StoreError
from src.dailyscout.store.sqlite import SQLiteArticleStore


def _article(title: str, link: str | None = None, score: int = 7) -> NewsArticle:
    return NewsArticle(
        title=title,
        link=link or f"https://example.com/{title.lower().replace(' ', '-')}",
        description=f"Description of {title}",
        published="2026-09-16",
        source="TestSource",
        region="EMEA",
        relevance_score=score,
        category="Tech",
        summary=f"Summary of {title}",
    )


@pytest.fixture()
def store(tmp_path):
    store = SQLiteArticleStore(path=str(tmp_path / "articles.db"))
    store.open({})
    yield store
    store.close()


class TestPersistence:
    """@AC-memory-5: a run's articles, scores and summaries are retained."""

    def test_delivered_articles_are_retained_with_their_fields(self, store) -> None:
        store.record_delivery([_article("Alpha", score=9)])

        now = datetime.now(timezone.utc)
        retained = store.delivered_between(now - timedelta(hours=1), now + timedelta(hours=1))

        assert len(retained) == 1
        assert retained[0].title == "Alpha"
        assert retained[0].relevance_score == 9
        assert retained[0].summary == "Summary of Alpha"
        assert retained[0].category == "Tech"

    def test_store_is_created_on_first_use(self, tmp_path) -> None:
        """No setup step: a new install must just work."""
        path = tmp_path / "nested" / "dir" / "articles.db"
        store = SQLiteArticleStore(path=str(path))
        store.open({})
        assert path.exists()
        store.close()

    def test_reopening_sees_previously_recorded_articles(self, tmp_path) -> None:
        """Persistence across process boundaries is the entire point."""
        path = str(tmp_path / "articles.db")
        first = SQLiteArticleStore(path=path)
        first.open({})
        first.record_delivery([_article("Durable")])
        first.close()

        second = SQLiteArticleStore(path=path)
        second.open({})
        assert second.has_delivered("https://example.com/durable")
        second.close()

    def test_recording_nothing_is_harmless(self, store) -> None:
        store.record_delivery([])
        now = datetime.now(timezone.utc)
        assert store.delivered_between(now - timedelta(days=1), now) == []


class TestCrossRunDeduplication:
    """@AC-memory-1, @AC-memory-3: seen once, not delivered again."""

    def test_delivered_article_is_recognised(self, store) -> None:
        store.record_delivery([_article("Seen")])
        assert store.has_delivered("https://example.com/seen") is True

    def test_undelivered_article_is_not_recognised(self, store) -> None:
        assert store.has_delivered("https://example.com/never") is False

    def test_empty_store_recognises_nothing(self, store) -> None:
        """@AC-memory-3: a first run must behave exactly as it always did."""
        assert store.has_delivered("https://example.com/anything") is False

    def test_missing_link_is_treated_as_unseen(self, store) -> None:
        """An article with no link cannot be identified across runs.

        Treating it as *seen* would suppress every subsequent link-less article;
        treating it as unseen risks a duplicate, which is the lesser harm.
        """
        assert store.has_delivered("") is False


class TestRetention:
    """@AC-memory-6, @AC-memory-7: bounded growth without costing a digest."""

    def _record_at(self, store, article, when: datetime) -> None:
        store.record_delivery([article])
        store._require_connection().execute(
            "UPDATE delivered_articles SET delivered_at = ? WHERE link = ?",
            (when.isoformat(), article.link),
        )
        store._require_connection().commit()

    def test_records_older_than_the_bound_are_removed(self, store) -> None:
        now = datetime.now(timezone.utc)
        self._record_at(store, _article("Ancient"), now - timedelta(days=120))
        self._record_at(store, _article("Recent"), now - timedelta(days=5))

        removed = store.prune(now - timedelta(days=90))

        assert removed == 1
        assert store.has_delivered("https://example.com/ancient") is False
        assert store.has_delivered("https://example.com/recent") is True

    def test_pruning_never_removes_records_inside_the_bound(self, store) -> None:
        now = datetime.now(timezone.utc)
        self._record_at(store, _article("Edge"), now - timedelta(days=89))

        assert store.prune(now - timedelta(days=90)) == 0
        assert store.has_delivered("https://example.com/edge") is True

    def test_pruning_an_empty_store_is_harmless(self, store) -> None:
        assert store.prune(datetime.now(timezone.utc)) == 0

    def test_runs_left_empty_are_cleaned_up(self, store) -> None:
        now = datetime.now(timezone.utc)
        self._record_at(store, _article("Old"), now - timedelta(days=200))
        store.prune(now - timedelta(days=90))

        remaining = store._require_connection().execute(
            "SELECT COUNT(*) AS n FROM runs"
        ).fetchone()["n"]
        assert remaining == 0


class TestFailureModes:
    """@AC-memory-8: an unusable store fails loudly rather than silently."""

    def test_unwritable_location_raises_naming_the_store(self, tmp_path) -> None:
        blocker = tmp_path / "not-a-dir"
        blocker.write_text("this is a file, not a directory")
        store = SQLiteArticleStore(path=str(blocker / "articles.db"))

        with pytest.raises(StoreError) as excinfo:
            store.open({})

        assert str(blocker) in str(excinfo.value)

    def test_using_an_unopened_store_raises(self) -> None:
        with pytest.raises(StoreError):
            SQLiteArticleStore(path="/tmp/unused.db").has_delivered("x")

    def test_unknown_schema_version_refuses_to_run(self, tmp_path) -> None:
        """A store written by a future build must not be silently misread."""
        path = str(tmp_path / "articles.db")
        store = SQLiteArticleStore(path=path)
        store.open({})
        store._require_connection().execute("UPDATE schema_version SET version = 99")
        store._require_connection().commit()
        store.close()

        with pytest.raises(StoreError, match="schema version"):
            SQLiteArticleStore(path=path).open({})


class TestReadPath:
    """The window query milestone M2 will consume."""

    def test_window_is_half_open(self, store) -> None:
        store.record_delivery([_article("Inside")])
        now = datetime.now(timezone.utc)

        assert len(store.delivered_between(now - timedelta(hours=1), now + timedelta(hours=1))) == 1
        # A window ending before the record starts excludes it.
        assert store.delivered_between(now - timedelta(days=2), now - timedelta(days=1)) == []

    def test_results_are_ordered_by_relevance(self, store) -> None:
        store.record_delivery([_article("Low", score=2), _article("High", score=9)])
        now = datetime.now(timezone.utc)

        found = store.delivered_between(now - timedelta(hours=1), now + timedelta(hours=1))

        assert [a.title for a in found] == ["High", "Low"]


class TestStoreSelection:
    """The store is resolved through the ADR-0010 registry like any adapter."""

    def test_default_store_is_sqlite(self) -> None:
        from src.dailyscout.plugins import create_store

        assert type(create_store({})).__name__ == "SQLiteArticleStore"

    def test_unknown_store_raises_and_lists_valid_names(self) -> None:
        from src.dailyscout.plugins import AdapterNotFoundError, create_store

        with pytest.raises(AdapterNotFoundError, match="sqlite"):
            create_store({"store": "postgres"})

    def test_store_path_comes_from_config(self, tmp_path) -> None:
        from src.dailyscout.plugins import create_store

        target = str(tmp_path / "custom.db")
        store = create_store({})
        store.open({"store_path": target})
        assert store.path == target
        store.close()

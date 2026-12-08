# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for report assembly (TASK-017), derived from period-report.feature."""

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from src.dailyscout.models import NewsArticle
from src.dailyscout.report.build import InvalidPeriodError, build_report, parse_period
from src.dailyscout.store.sqlite import SQLiteArticleStore

NOW = datetime(2026, 9, 16, 12, 0, tzinfo=timezone.utc)


def _article(title: str) -> NewsArticle:
    return NewsArticle(
        title=title,
        link=f"https://example.com/{title.lower()}",
        description="d",
        published="2026-09-01",
        source="Src",
        region="EMEA",
        relevance_score=7,
        category="Tech",
        summary=f"Summary of {title}",
    )


@pytest.fixture()
def store_path(tmp_path):
    return str(tmp_path / "articles.db")


def _seed(path: str, entries: list[tuple[str, datetime]]) -> None:
    store = SQLiteArticleStore(path=path)
    store.open({})
    for title, when in entries:
        article = _article(title)
        store.record_delivery([article])
        store._require_connection().execute(
            "UPDATE delivered_articles SET delivered_at = ? WHERE link = ?",
            (when.isoformat(), article.link),
        )
    store._require_connection().commit()
    store.close()


class TestParsePeriod:
    def test_days_weeks_months(self) -> None:
        assert parse_period("7d") == timedelta(days=7)
        assert parse_period("2w") == timedelta(days=14)
        assert parse_period("3m") == timedelta(days=90)

    def test_case_and_spacing_tolerated(self) -> None:
        assert parse_period(" 30D ") == timedelta(days=30)

    def test_unparseable_period_explains_the_accepted_forms(self) -> None:
        with pytest.raises(InvalidPeriodError, match="7d"):
            parse_period("last month")

    def test_zero_is_rejected(self) -> None:
        with pytest.raises(InvalidPeriodError):
            parse_period("0d")


class TestWindow:
    """@AC-report-1, @AC-report-8 — the window is the reader's."""

    def test_covers_only_articles_inside_the_window(self, store_path) -> None:
        _seed(store_path, [("Inside", NOW - timedelta(days=5)),
                           ("Outside", NOW - timedelta(days=60))])

        articles, _, _ = build_report({"store_path": store_path}, timedelta(days=30), now=NOW)

        assert [a.title for a in articles] == ["Inside"]

    def test_period_reflects_the_requested_window(self, store_path) -> None:
        _seed(store_path, [])
        _, period, _ = build_report({"store_path": store_path}, timedelta(days=7), now=NOW)

        assert period.end == NOW
        assert period.start == NOW - timedelta(days=7)
        assert period.truncated_by_retention is False


class TestRetentionTruncation:
    """@AC-report-9 — never let a clamped window read as a quiet sector."""

    def test_window_beyond_retention_is_flagged(self, store_path) -> None:
        _seed(store_path, [("Recent", NOW - timedelta(days=5))])

        _, period, _ = build_report(
            {"store_path": store_path, "retention_days": 90},
            timedelta(days=180),
            now=NOW,
        )

        assert period.truncated_by_retention is True
        assert period.start == NOW - timedelta(days=90), "window clamped to retention"

    def test_window_within_retention_is_not_flagged(self, store_path) -> None:
        _seed(store_path, [])
        _, period, _ = build_report(
            {"store_path": store_path, "retention_days": 90}, timedelta(days=30), now=NOW
        )
        assert period.truncated_by_retention is False


class TestReadOnly:
    """@AC-report-2, @AC-report-4 — a report fetches nothing and changes nothing."""

    def test_articles_outside_the_window_survive_a_report(self, store_path) -> None:
        """The specific write this guards against is a prune on the read path.

        An earlier version of this test seeded only articles *inside* the
        window, so a `store.prune(start)` slipped onto the read path deleted
        nothing and the test passed. Mutation testing caught that; the fixture
        now spans the window boundary so any boundary-aligned write shows up.
        """
        _seed(store_path, [("Inside", NOW - timedelta(days=2)),
                           ("Outside", NOW - timedelta(days=200))])

        build_report({"store_path": store_path}, timedelta(days=30), now=NOW)

        remaining = sqlite3.connect(store_path).execute(
            "SELECT title FROM delivered_articles ORDER BY title"
        ).fetchall()
        assert [r[0] for r in remaining] == ["Inside", "Outside"], (
            "a report deleted history outside its window — the read path is writing"
        )

    def test_stored_history_is_byte_identical_afterwards(self, store_path) -> None:
        _seed(store_path, [("A", NOW - timedelta(days=2)),
                           ("B", NOW - timedelta(days=3)),
                           ("Old", NOW - timedelta(days=200))])
        with open(store_path, "rb") as handle:
            before = handle.read()

        build_report({"store_path": store_path}, timedelta(days=30), now=NOW)

        with open(store_path, "rb") as handle:
            assert handle.read() == before, "producing a report modified the store"

    def test_row_counts_are_unchanged(self, store_path) -> None:
        _seed(store_path, [("A", NOW - timedelta(days=2))])
        count = lambda: sqlite3.connect(store_path).execute(  # noqa: E731
            "SELECT COUNT(*) FROM delivered_articles"
        ).fetchone()[0]
        before = count()

        build_report({"store_path": store_path}, timedelta(days=30), now=NOW)

        assert count() == before

    def test_no_source_adapter_is_constructed(self, store_path, monkeypatch) -> None:
        """@AC-report-2 — reporting must never reach a feed."""
        import src.dailyscout.plugins as plugins

        def _boom(*args, **kwargs):
            raise AssertionError("build_report constructed a source adapter")

        monkeypatch.setattr(plugins, "create_source", _boom)
        _seed(store_path, [("A", NOW - timedelta(days=1))])

        articles, _, _ = build_report({"store_path": store_path}, timedelta(days=7), now=NOW)
        assert len(articles) == 1

    def test_no_network_call_is_made(self, store_path) -> None:
        from unittest.mock import patch

        _seed(store_path, [("A", NOW - timedelta(days=1))])
        with patch("socket.socket") as sock:
            build_report({"store_path": store_path}, timedelta(days=7), now=NOW)
        sock.assert_not_called()


class TestEmptyAndFailure:
    def test_empty_window_returns_no_articles_without_error(self, store_path) -> None:
        """@AC-report-5 — an empty period is an answer, not a failure."""
        _seed(store_path, [("Old", NOW - timedelta(days=200))])

        articles, period, _ = build_report(
            {"store_path": store_path}, timedelta(days=7), now=NOW
        )

        assert articles == []
        assert period.end == NOW

    def test_reporting_before_anything_was_delivered(self, store_path) -> None:
        """@AC-report-6 — a new user gets an explanation, not a crash."""
        articles, _, _ = build_report({"store_path": store_path}, timedelta(days=30), now=NOW)
        assert articles == []

    def test_unreadable_store_propagates(self, tmp_path) -> None:
        """An unreadable store must not look like a quiet period."""
        from src.dailyscout.store.base import StoreError

        blocker = tmp_path / "blocker"
        blocker.write_text("a file where a directory must be")

        with pytest.raises(StoreError):
            build_report(
                {"store_path": str(blocker / "articles.db")}, timedelta(days=7), now=NOW
            )


class TestDeterminism:
    """@AC-report-3 — same window, unchanged data, same answer."""

    def test_same_window_returns_the_same_articles_in_the_same_order(
        self, store_path
    ) -> None:
        _seed(store_path, [("A", NOW - timedelta(days=1)), ("B", NOW - timedelta(days=2))])

        first, _, _ = build_report({"store_path": store_path}, timedelta(days=30), now=NOW)
        second, _, _ = build_report({"store_path": store_path}, timedelta(days=30), now=NOW)

        assert [a.title for a in first] == [a.title for a in second]

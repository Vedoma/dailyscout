# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Collecting every run and delivering when due (TASK-058, ADR-0025).

Derived from docs/spec/behavior/scheduled-delivery.feature. Each test drives
main() with a real SQLite store and stubbed source, model and delivery; the
history a test needs is written through the store's own methods.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.models import NewsArticle
from src.dailyscout.store.base import ArticleStore
from src.dailyscout.store.sqlite import SQLiteArticleStore

WEEKLY = {"delivery_schedule": "weekly", "delivery_weekday": "monday"}


def _article(n: int, score: int = 7) -> NewsArticle:
    return NewsArticle(
        title=f"Story {n}",
        link=f"https://ex.com/{n}",
        description="",
        published="",
        source="Wire",
        region="",
        relevance_score=score,
        category="Tech",
    )


class Harness:
    def __init__(self, tmp_path, **config) -> None:
        self.path = str(tmp_path / "s.db")
        self.config = {"store_path": self.path, "retention_days": 365, **WEEKLY, **config}

    def store(self) -> SQLiteArticleStore:
        store = SQLiteArticleStore(path=self.path)
        store.open({})
        return store

    def delivered_long_ago(self) -> None:
        """A last delivery older than any weekly boundary: a delivery is due."""
        store = self.store()
        store.record_empty_delivery(at=datetime.now(timezone.utc) - timedelta(days=8))
        store.close()

    def delivered_just_now(self) -> None:
        """A last delivery after the latest boundary: nothing is due."""
        store = self.store()
        store.record_empty_delivery()
        store.close()

    def run(self, articles, deliver_ok=True, dry_run=False, store=None):
        self.llm = MagicMock()
        self.llm.filter_and_categorize.side_effect = lambda arts, cfg: sorted(
            arts, key=lambda a: -a.relevance_score
        )[: cfg["top_n_stories"]]
        self.llm.generate_summaries.side_effect = lambda arts, cfg: [
            setattr(a, "summary", f"Summary of {a.title}") or a for a in arts
        ]
        self.llm.usage.return_value = None
        self.delivery = MagicMock()
        self.delivery.deliver.return_value = deliver_ok
        self.delivery.format_period_message.side_effect = lambda arts, title: {
            "title": title,
            "links": [a.link for a in arts],
        }
        self.source = MagicMock()
        self.source.fetch.return_value = list(articles)
        with (
            patch("src.dailyscout.pipeline.load_config", return_value=dict(self.config)),
            patch("src.dailyscout.pipeline.create_source", return_value=self.source),
            patch("src.dailyscout.pipeline.create_llm", return_value=self.llm),
            patch("src.dailyscout.pipeline.create_delivery", return_value=self.delivery),
            patch(
                "src.dailyscout.pipeline.create_store",
                return_value=store or SQLiteArticleStore(path=self.path),
            ),
        ):
            from src.dailyscout.pipeline import main

            return main(dry_run=dry_run)

    @property
    def message(self):
        return self.delivery.deliver.call_args.args[0]


@pytest.fixture()
def h(tmp_path) -> Harness:
    return Harness(tmp_path)


class TestDailyIsUnchanged:
    def test_no_schedule_delivers_every_run_and_collects_nothing(self, tmp_path) -> None:
        """@AC-schedule-1."""
        h = Harness(tmp_path)
        h.config = {"store_path": h.path}
        h.delivery = None

        llm = MagicMock()
        llm.filter_and_categorize.side_effect = lambda arts, cfg: arts
        llm.generate_summaries.side_effect = lambda arts, cfg: arts
        delivery = MagicMock()
        delivery.deliver.return_value = True
        source = MagicMock()
        source.fetch.return_value = [_article(1)]
        with (
            patch("src.dailyscout.pipeline.load_config", return_value=h.config),
            patch("src.dailyscout.pipeline.create_source", return_value=source),
            patch("src.dailyscout.pipeline.create_llm", return_value=llm),
            patch("src.dailyscout.pipeline.create_delivery", return_value=delivery),
            patch("src.dailyscout.pipeline.create_store", return_value=SQLiteArticleStore(path=h.path)),
        ):
            from src.dailyscout.pipeline import main

            assert main() == 0

        delivery.format_message.assert_called_once()
        delivery.format_period_message.assert_not_called()
        store = h.store()
        assert store.has_delivered("https://ex.com/1")
        assert not store.has_collected("https://ex.com/1")


class TestCollecting:
    def test_before_the_delivery_is_due_a_run_only_collects(self, h, caplog) -> None:
        """@AC-schedule-2."""
        h.delivered_just_now()
        caplog.set_level("INFO")

        assert h.run([_article(1), _article(2)]) == 0

        h.delivery.deliver.assert_not_called()
        store = h.store()
        assert store.has_collected("https://ex.com/1") and store.has_collected("https://ex.com/2")
        assert not store.has_delivered("https://ex.com/1")
        [collected] = [a for a in store.collected_between(
            datetime.now(timezone.utc) - timedelta(hours=1),
            datetime.now(timezone.utc) + timedelta(hours=1),
        ) if a.link.endswith("/1")]
        assert collected.summary == "Summary of Story 1"
        assert "Next weekly delivery is due on " in caplog.text

    def test_collection_is_bounded_per_run(self, tmp_path) -> None:
        h = Harness(tmp_path, collect_max_per_run=2, top_n_stories=10)
        h.delivered_just_now()

        h.run([_article(n, score=n) for n in range(1, 6)])

        store = h.store()
        assert [store.has_collected(f"https://ex.com/{n}") for n in range(1, 6)] == [
            False, False, False, True, True
        ]
        assert h.llm.filter_and_categorize.call_args.args[1]["top_n_stories"] == 2

    def test_an_article_is_collected_once(self, h) -> None:
        """@AC-schedule-5."""
        h.delivered_just_now()
        h.run([_article(1)])

        h.run([_article(1), _article(2)])

        [given] = h.llm.filter_and_categorize.call_args.args[:1]
        assert [a.link for a in given] == ["https://ex.com/2"]

    def test_nothing_new_calls_no_model(self, h) -> None:
        h.run([_article(1)])  # the first run delivers it

        code = h.run([_article(1)])

        assert code == 0
        h.llm.filter_and_categorize.assert_not_called()


class TestDelivering:
    def test_the_first_run_ever_delivers_what_it_collected(self, h) -> None:
        assert h.run([_article(1)]) == 0

        assert h.message["links"] == ["https://ex.com/1"]
        assert h.store().has_delivered("https://ex.com/1")

    def test_a_due_run_delivers_the_period_under_its_title(self, h) -> None:
        """@AC-schedule-3."""
        h.delivered_long_ago()
        store = h.store()
        store.record_collection([_article(1, score=6)], at=datetime.now(timezone.utc) - timedelta(days=3))
        store.close()

        assert h.run([_article(2, score=9)]) == 0

        assert h.message["links"] == ["https://ex.com/2", "https://ex.com/1"]
        assert h.message["title"].startswith("Weekly Tech & Business Digest — ")
        store = h.store()
        assert store.has_delivered("https://ex.com/1") and store.has_delivered("https://ex.com/2")
        assert store.last_delivery_at() > datetime.now(timezone.utc) - timedelta(minutes=1)

    def test_after_delivering_the_next_run_only_collects(self, h) -> None:
        h.delivered_long_ago()
        h.run([_article(1)])

        h.run([_article(2)])

        h.delivery.deliver.assert_not_called()
        assert h.store().has_collected("https://ex.com/2")

    def test_a_digest_holds_the_best_and_the_rest_are_not_lost(self, tmp_path) -> None:
        """@AC-schedule-6."""
        h = Harness(tmp_path, top_n_stories=2)
        h.delivered_long_ago()

        h.run([_article(1, 5), _article(2, 9), _article(3, 7)])

        assert h.message["links"] == ["https://ex.com/2", "https://ex.com/3"]
        store = h.store()
        assert not store.has_delivered("https://ex.com/1")
        now = datetime.now(timezone.utc)
        reported = store.collected_between(now - timedelta(hours=1), now + timedelta(hours=1))
        assert {a.link for a in reported} == {f"https://ex.com/{n}" for n in (1, 2, 3)}
        # The left-out article never reaches a later period.
        assert store.collected_since(store.last_delivery_at()) == []

    def test_a_failed_delivery_keeps_the_period(self, h) -> None:
        """@AC-schedule-7."""
        h.delivered_long_ago()

        assert h.run([_article(1)], deliver_ok=False) == 1
        assert not h.store().has_delivered("https://ex.com/1")

        assert h.run([_article(2)]) == 0
        assert sorted(h.message["links"]) == ["https://ex.com/1", "https://ex.com/2"]

    def test_an_empty_period_is_closed_without_a_message(self, h, caplog) -> None:
        """@AC-schedule-8."""
        h.delivered_long_ago()
        caplog.set_level("INFO")

        assert h.run([]) == 0

        h.delivery.deliver.assert_not_called()
        assert "The period had nothing to deliver." in caplog.text
        assert h.store().last_delivery_at() > datetime.now(timezone.utc) - timedelta(minutes=1)
        # The next run is not due, so it does not send a one-day digest.
        h.run([_article(1)])
        h.delivery.deliver.assert_not_called()

    def test_a_dry_run_collects_and_delivers_nothing(self, h, capsys) -> None:
        h.delivered_long_ago()

        assert h.run([_article(1)], dry_run=True) == 0

        assert "would be collected" in capsys.readouterr().out
        store = h.store()
        assert not store.has_collected("https://ex.com/1")
        h.llm.generate_summaries.assert_not_called()


class TestUnsupportedStore:
    def test_a_store_without_collection_is_refused_before_fetching(self, h, caplog) -> None:
        """@AC-schedule-10."""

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

        assert h.run([_article(1)], store=Minimal()) == 1

        h.source.fetch.assert_not_called()
        assert "Minimal cannot keep collected articles" in caplog.text
        assert "weekly" in caplog.text

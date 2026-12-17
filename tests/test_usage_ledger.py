# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The usage ledger (TASK-065, ADR-0026; @AC-cost-3, @AC-cost-5, @AC-cost-6)."""

import logging
import sqlite3
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.llm.base import ModelUsage
from src.dailyscout.models import NewsArticle
from src.dailyscout.store.base import ArticleStore, StoreError
from src.dailyscout.store.sqlite import SCHEMA_VERSION, SQLiteArticleStore

T0 = datetime(2026, 12, 1, 8, tzinfo=timezone.utc)


@pytest.fixture()
def store(tmp_path):
    store = SQLiteArticleStore(path=str(tmp_path / "s.db"))
    store.open({})
    yield store
    store.close()


def _usage(**models) -> dict[str, ModelUsage]:
    return {n: ModelUsage(calls=c, input_tokens=i, output_tokens=o) for n, (c, i, o) in models.items()}


class TestLedger:
    def test_tokens_are_kept_per_command_and_model(self, store) -> None:
        store.record_usage("run", _usage(a=(2, 100, 10), b=(1, 50, 5)), at=T0)
        store.record_usage("kb ask", _usage(a=(1, 7, 3)), at=T0 + timedelta(hours=1))

        entries = store.usage_between(T0, T0 + timedelta(days=1))

        assert [(e.command, e.model, e.calls, e.input_tokens, e.output_tokens) for e in entries] == [
            ("run", "a", 2, 100, 10),
            ("run", "b", 1, 50, 5),
            ("kb ask", "a", 1, 7, 3),
        ]
        assert entries[0].recorded_at == T0

    def test_the_window_is_half_open(self, store) -> None:
        store.record_usage("run", _usage(a=(1, 1, 1)), at=T0)

        assert store.usage_between(T0 + timedelta(seconds=1), T0 + timedelta(days=1)) == []
        assert store.usage_between(T0 - timedelta(days=1), T0) == []
        assert len(store.usage_between(T0, T0 + timedelta(seconds=1))) == 1

    def test_no_money_is_kept(self, store) -> None:
        """@AC-cost-5: tokens are kept; costing happens when read."""
        columns = [row[1] for row in store._require_connection().execute("PRAGMA table_info(usage_ledger)")]

        assert not any("cost" in c or "price" in c for c in columns)

    def test_pruned_with_history_but_not_counted(self, store) -> None:
        store.record_usage("run", _usage(a=(1, 1, 1)), at=T0 - timedelta(days=400))
        store.record_usage("run", _usage(a=(1, 1, 1)), at=T0)

        assert store.prune(T0 - timedelta(days=365)) == 0
        assert len(store.usage_between(T0 - timedelta(days=500), T0 + timedelta(days=1))) == 1

    def test_a_version_three_store_migrates(self, tmp_path) -> None:
        path = tmp_path / "v3.db"
        store = SQLiteArticleStore(path=str(path))
        store.open({})
        store._require_connection().execute("DROP TABLE usage_ledger")
        store._require_connection().execute("UPDATE schema_version SET version = 3")
        store._require_connection().commit()
        store.close()

        store = SQLiteArticleStore(path=str(path))
        store.open({})
        store.record_usage("run", _usage(a=(1, 1, 1)), at=T0)

        assert SCHEMA_VERSION >= 4
        assert len(store.usage_between(T0, T0 + timedelta(seconds=1))) == 1
        store.close()

    def test_a_third_party_store_keeps_nothing(self) -> None:
        class Minimal(ArticleStore):
            def open(self, config): ...
            def has_delivered(self, link): return False
            def record_delivery(self, articles): ...
            def delivered_between(self, start, end): return []
            def prune(self, older_than): return 0
            def close(self): ...

        Minimal().record_usage("run", _usage(a=(1, 1, 1)))
        with pytest.raises(NotImplementedError, match="Minimal does not keep usage"):
            Minimal().usage_between(T0, T0)


def _run(tmp_path, store) -> int:
    article = NewsArticle(
        title="T", link="https://ex.com/1", description="", published="",
        source="S", region="", relevance_score=8, category="Tech",
    )
    llm = MagicMock()
    llm.filter_and_categorize.side_effect = lambda arts, cfg: arts
    llm.generate_summaries.side_effect = lambda arts, cfg: arts
    llm.usage.return_value = _usage(m=(3, 300, 30))
    delivery = MagicMock()
    delivery.deliver.return_value = True
    source = MagicMock()
    source.fetch.return_value = [article]
    with (
        patch("src.dailyscout.pipeline.load_config", return_value={"store_path": str(tmp_path / "s.db")}),
        patch("src.dailyscout.pipeline.create_source", return_value=source),
        patch("src.dailyscout.pipeline.create_llm", return_value=llm),
        patch("src.dailyscout.pipeline.create_delivery", return_value=delivery),
        patch("src.dailyscout.pipeline.create_store", return_value=store),
    ):
        from src.dailyscout.pipeline import main

        return main()


class TestRecording:
    def test_a_run_keeps_its_usage(self, tmp_path) -> None:
        """@AC-cost-3."""
        assert _run(tmp_path, SQLiteArticleStore(path=str(tmp_path / "s.db"))) == 0

        store = SQLiteArticleStore(path=str(tmp_path / "s.db"))
        store.open({})
        now = datetime.now(timezone.utc)
        [entry] = store.usage_between(now - timedelta(minutes=5), now + timedelta(minutes=5))
        assert (entry.command, entry.model, entry.calls) == ("run", "m", 3)

    def test_failing_to_keep_usage_does_not_fail_the_run(self, tmp_path, caplog) -> None:
        """@AC-cost-6."""

        class Failing(SQLiteArticleStore):
            def record_usage(self, command, usage, at=None):
                raise StoreError("disk full")

        caplog.set_level(logging.WARNING)

        assert _run(tmp_path, Failing(path=str(tmp_path / "s.db"))) == 0
        assert "Could not keep this run's usage: disk full" in caplog.text

    def test_kb_ask_keeps_its_usage(self, tmp_path) -> None:
        from tests.test_kb_ask import FakeLLM, Setup, _article

        setup = Setup(tmp_path)
        setup.deliver(_article(1))
        setup.build()

        setup.ask("Acme", FakeLLM())

        connection = sqlite3.connect(setup.store_path)
        rows = connection.execute("SELECT command, model FROM usage_ledger").fetchall()
        assert ("kb ask", "fake-writer") in rows

    def test_the_mcp_server_keeps_nothing(self, tmp_path) -> None:
        """@AC-ask-9: kb serve writes nothing, not even usage."""
        from src.dailyscout.kb import ask as asking

        store = MagicMock()
        with patch.object(asking, "load_documents", return_value=[]), patch.object(
            asking, "_select", return_value=[MagicMock()]
        ), patch.object(asking, "create_llm") as create_llm:
            llm = create_llm.return_value
            type(llm).answer_question = MagicMock()
            llm.usage.return_value = _usage(m=(1, 1, 1))
            asking.ask(store, {}, "Acme?", keep_usage=False)

        store.record_usage.assert_not_called()

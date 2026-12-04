# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""What a paid source spends: counted, priced, capped (TASK-080, ADR-0028).

The pipeline half of @AC-x-3 and @AC-x-4, with a stand-in paid source; the X
adapter itself is TASK-081.
"""

import logging
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from src.dailyscout.cost import ledger_cost, month_spend, render_cost, source_lines
from src.dailyscout.models import NewsArticle
from src.dailyscout.sources.base import SourceAdapter
from src.dailyscout.sources.combined import CombinedSource
from src.dailyscout.store.base import UsageEntry
from src.dailyscout.store.sqlite import SQLiteArticleStore

NOW = datetime.now(timezone.utc)
PRICES = {"prices": {"currency": "USD", "sources": {"paid": {"post_read": 0.005}}}}


class Paid(SourceAdapter):
    """Reads one post per cent of budget left, at most ten."""

    def __init__(self) -> None:
        self.remaining: float | None = "unset"  # type: ignore[assignment]
        self.prices: dict = {}
        self.read = 0

    def set_budget(self, remaining, prices):
        self.remaining, self.prices = remaining, prices

    def fetch(self, config):
        cap = 10
        if self.remaining is not None:
            cap = min(cap, int(self.remaining / self.prices["post_read"] + 1e-9))
        self.read = cap
        return [
            NewsArticle(f"Post {n}", f"https://paid.example/{n}", "", "", "Paid", "", relevance_score=5)
            for n in range(cap)
        ]

    def usage(self):
        return {"post_read": self.read} if self.read else {}


class Free(SourceAdapter):
    def fetch(self, config):
        return []


def _entry(days_ago: float, source: str, unit: str, count: int) -> UsageEntry:
    return UsageEntry(NOW - timedelta(days=days_ago), "run", source, count, 0, 0, 0, "source", unit)


class TestInterface:
    def test_a_free_source_spends_nothing(self) -> None:
        free = Free()
        free.set_budget(1.0, {})

        assert free.usage() == {}
        assert free.parts("rss") == [("rss", free)]

    def test_a_combined_source_lists_its_named_parts(self) -> None:
        paid, free = Paid(), Free()

        assert CombinedSource([("rss", free), ("paid", paid)]).parts("combined") == [
            ("rss", free),
            ("paid", paid),
        ]


class TestCosting:
    def test_source_units_are_priced_beside_models(self) -> None:
        cost = ledger_cost([_entry(1, "paid", "post_read", 200), _entry(1, "paid", "user_read", 2)], PRICES)

        assert cost.per_model == {"paid post_read": 1.0}
        assert cost.unpriced == ["paid user_read"]

    def test_month_spend_counts_only_that_source(self) -> None:
        entries = [_entry(1, "paid", "post_read", 100), _entry(1, "other", "post_read", 900)]

        assert month_spend(entries, "paid", {"prices": {"sources": {"paid": {"post_read": 0.01}, "other": {"post_read": 1}}}}) == 1.0

    def test_log_lines(self) -> None:
        """@AC-x-3."""
        assert source_lines("paid", {"post_read": 87}, PRICES) == [
            "Source usage: paid — 87 post_read",
            "Source cost: paid — 0.4350 USD",
        ]
        assert source_lines("paid", {"post_read": 1}, {})[1] == (
            "Source cost: paid — not stated, because no unit used has a price"
        )

    def test_the_cost_command_lists_sources(self) -> None:
        out = render_cost([_entry(2, "paid", "post_read", 400)], NOW - timedelta(days=30), NOW, PRICES)

        assert "By source:\n  paid: 400 post_read — 2.0000 USD" in out
        assert "Total: 2.0000 USD" in out
        assert "  run: 2.0000 USD" in out


def _run(tmp_path, paid, config, store=None):
    llm = MagicMock()
    llm.filter_and_categorize.side_effect = lambda arts, cfg: arts[:3]
    llm.generate_summaries.side_effect = lambda arts, cfg: arts
    llm.usage.return_value = None
    delivery = MagicMock()
    delivery.deliver.return_value = True
    db = str(tmp_path / "s.db")
    with (
        patch("src.dailyscout.pipeline.load_config", return_value={"store_path": db, "source": "paid", **config}),
        patch("src.dailyscout.pipeline.create_source", return_value=paid),
        patch("src.dailyscout.pipeline.create_llm", return_value=llm),
        patch("src.dailyscout.pipeline.create_delivery", return_value=delivery),
        patch("src.dailyscout.pipeline.create_store", return_value=store or SQLiteArticleStore(path=db)),
    ):
        from src.dailyscout.pipeline import main

        return main()


class TestPipeline:
    def test_without_a_budget_the_source_gets_none_and_its_prices(self, tmp_path) -> None:
        paid = Paid()

        _run(tmp_path, paid, PRICES)

        assert paid.remaining is None
        assert paid.prices == {"post_read": 0.005}

    def test_the_budget_is_what_this_month_left(self, tmp_path) -> None:
        """@AC-x-4."""
        db = str(tmp_path / "s.db")
        store = SQLiteArticleStore(path=db)
        store.open({})
        store.record_source_usage("run", "paid", {"post_read": 1_996}, at=NOW - timedelta(minutes=1))
        if NOW.day > 1:  # last month's spend never counts
            store.record_source_usage("run", "paid", {"post_read": 99_999}, at=NOW.replace(day=1) - timedelta(days=1))
        store.close()
        paid = Paid()

        _run(tmp_path, paid, {**PRICES, "paid": {"monthly_budget": 10}})

        assert round(paid.remaining, 6) == 0.02
        assert paid.read == 4

    def test_what_was_read_is_logged_and_kept(self, tmp_path, caplog) -> None:
        """@AC-x-3."""
        caplog.set_level(logging.INFO)
        paid = Paid()

        _run(tmp_path, paid, PRICES)

        assert "Source usage: paid — 10 post_read" in caplog.text
        assert "Source cost: paid — 0.0500 USD" in caplog.text
        store = SQLiteArticleStore(path=str(tmp_path / "s.db"))
        store.open({})
        [entry] = [e for e in store.usage_between(NOW - timedelta(hours=1), NOW + timedelta(hours=1)) if e.kind == "source"]
        assert (entry.model, entry.unit, entry.calls) == ("paid", "post_read", 10)
        store.close()

    def test_an_unreadable_ledger_keeps_the_per_run_bound(self, tmp_path, caplog) -> None:
        class NoLedger(SQLiteArticleStore):
            def usage_between(self, start, end):
                raise NotImplementedError("NoLedger does not keep usage")

        paid = Paid()

        _run(tmp_path, paid, {**PRICES, "paid": {"monthly_budget": 1}}, NoLedger(path=str(tmp_path / "s.db")))

        assert paid.remaining == 1
        assert "Cannot read this month's spend for paid" in caplog.text


def test_a_version_five_ledger_gains_kind_and_unit(tmp_path) -> None:
    db = tmp_path / "v5.db"
    store = SQLiteArticleStore(path=str(db))
    store.open({})
    connection = store._require_connection()
    connection.execute("DROP TABLE usage_ledger")
    connection.execute(
        "CREATE TABLE usage_ledger (id INTEGER PRIMARY KEY AUTOINCREMENT, recorded_at TEXT NOT NULL,"
        " command TEXT NOT NULL, model TEXT NOT NULL, calls INTEGER NOT NULL, input_tokens INTEGER NOT NULL,"
        " output_tokens INTEGER NOT NULL, calls_without_counts INTEGER NOT NULL)"
    )
    connection.execute(
        "INSERT INTO usage_ledger (recorded_at, command, model, calls, input_tokens, output_tokens,"
        " calls_without_counts) VALUES (?, 'run', 'm', 1, 10, 1, 0)",
        (NOW.isoformat(),),
    )
    connection.execute("UPDATE schema_version SET version = 5")
    connection.commit()
    store.close()

    store = SQLiteArticleStore(path=str(db))
    store.open({})
    [old] = store.usage_between(NOW - timedelta(seconds=1), NOW + timedelta(seconds=1))
    assert (old.kind, old.unit) == ("model", "")
    store.close()

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""`dailyscout cost` (TASK-066, ADR-0026; @AC-cost-4, @AC-cost-5)."""

import json
from datetime import datetime, timedelta, timezone

from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.cost import period_cost, render_cost
from src.dailyscout.llm.base import ModelUsage
from src.dailyscout.store.base import UsageEntry
from src.dailyscout.store.sqlite import SQLiteArticleStore

END = datetime(2026, 12, 31, tzinfo=timezone.utc)
START = END - timedelta(days=30)
PRICES = {"prices": {"currency": "EUR", "models": {"big": {"input": 3, "output": 15}}}}


def _entry(days_ago: float, command: str, model: str, i: int, o: int) -> UsageEntry:
    return UsageEntry(END - timedelta(days=days_ago), command, model, 1, i, o)


ENTRIES = [
    _entry(10, "run", "big", 1_000_000, 0),
    _entry(5, "kb build", "big", 0, 100_000),
    _entry(2, "kb ask", "small", 50_000, 5_000),
    _entry(1, "run", "big", 1_000_000, 0),
]


class TestRender:
    def test_total_per_model_and_per_command(self) -> None:
        """@AC-cost-4."""
        out = render_cost(ENTRIES, START, END, PRICES)

        assert "Daily Scout cost: 2026-12-01 to 2026-12-31" in out
        assert "Total: 7.5000 EUR (leaves out unpriced: small)" in out
        assert "  big: 3 call(s), 2,000,000 input / 100,000 output tokens — 7.5000 EUR" in out
        assert "  small: 1 call(s), 50,000 input / 5,000 output tokens — no price" in out
        assert "  run: 6.0000 EUR" in out
        assert "  kb build: 1.5000 EUR" in out
        assert "  kb ask: not stated, no model used has a price" in out
        assert out.index("  run:") < out.index("  kb build:") < out.index("  kb ask:")

    def test_average_from_the_first_entry_and_a_month(self) -> None:
        """@AC-cost-4: ten days since the first entry."""
        out = render_cost(ENTRIES, START, END, PRICES)

        assert "Average per day: 0.7500 EUR over 10 day(s)." in out
        assert "A 30-day month at that average: 22.5000 EUR." in out

    def test_a_changed_price_reprices_the_past(self) -> None:
        """@AC-cost-5."""
        cheaper = {"prices": {"currency": "EUR", "models": {"big": {"input": 1.5, "output": 7.5}}}}

        assert "Total: 3.7500 EUR" in render_cost(ENTRIES, START, END, cheaper)

    def test_an_empty_period(self) -> None:
        out = render_cost([], START, END, PRICES)

        assert out.endswith("No usage was kept in this period.\n")

    def test_without_prices_only_tokens(self) -> None:
        out = render_cost(ENTRIES, START, END, {})

        assert "No prices are configured, so only tokens and units are shown." in out
        assert "Total: not stated, no model used has a price" in out
        assert "Average per day" not in out

    def test_retention_is_stated(self) -> None:
        out = render_cost([], START, END, PRICES, truncated_by_retention=True)

        assert "Earlier usage was not retained" in out

    def test_pure(self) -> None:
        assert render_cost(ENTRIES, START, END, PRICES) == render_cost(ENTRIES, START, END, PRICES)


class TestCommand:
    def _setup(self, tmp_path, **config):
        db = str(tmp_path / "s.db")
        store = SQLiteArticleStore(path=db)
        store.open({})
        now = datetime.now(timezone.utc)
        store.record_usage("run", {"big": ModelUsage(2, 1_000_000, 0)}, at=now - timedelta(days=3))
        store.record_usage("run", {"big": ModelUsage(1, 0, 0)}, at=now - timedelta(days=60))
        store.close()
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"store_path": db, **config}))
        return path

    def test_the_command_reads_the_window(self, tmp_path) -> None:
        path = self._setup(tmp_path, **PRICES)

        result = CliRunner().invoke(cli, ["cost", "--config", str(path)])

        assert result.exit_code == 0, result.output
        assert "Total: 3.0000 EUR" in result.output
        assert "  big: 2 call(s)" in result.output

    def test_since_widens_it(self, tmp_path) -> None:
        path = self._setup(tmp_path, **PRICES)

        result = CliRunner().invoke(cli, ["cost", "--since", "3m", "--config", str(path)])

        assert "  big: 3 call(s)" in result.output

    def test_a_bad_period_is_refused(self, tmp_path) -> None:
        path = self._setup(tmp_path)

        result = CliRunner().invoke(cli, ["cost", "--since", "soon", "--config", str(path)])

        assert result.exit_code == 1
        assert "Use a number followed by d, w or m" in result.output

    def test_an_empty_store_is_a_successful_answer(self, tmp_path) -> None:
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"store_path": str(tmp_path / "new.db")}))

        result = CliRunner().invoke(cli, ["cost", "--config", str(path)])

        assert result.exit_code == 0
        assert "No usage was kept in this period." in result.output

    def test_retention_clamps_and_says_so(self, tmp_path) -> None:
        path = self._setup(tmp_path, retention_days=30)

        result = CliRunner().invoke(cli, ["cost", "--since", "3m", "--config", str(path)])

        assert "Earlier usage was not retained" in result.output

    def test_it_is_listed(self) -> None:
        assert "cost" in CliRunner().invoke(cli, ["--help"]).output


def test_period_cost_reads_the_store(tmp_path) -> None:
    db = str(tmp_path / "s.db")
    store = SQLiteArticleStore(path=db)
    store.open({})
    store.record_usage("kb ask", {"big": ModelUsage(1, 0, 1_000_000)}, at=END - timedelta(days=1))
    store.close()

    out = period_cost({"store_path": db, **PRICES}, timedelta(days=30), now=END)

    assert "  kb ask: 15.0000 EUR" in out

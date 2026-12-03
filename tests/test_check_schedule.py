# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""`dailyscout check` shows the schedule (TASK-059, ADR-0025, @AC-schedule-9)."""

import hashlib
import json
from datetime import datetime, timedelta, timezone

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.store.sqlite import SQLiteArticleStore, read_last_delivery


def _check(tmp_path, **config):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"store_path": str(tmp_path / "s.db"), **config}))
    return CliRunner().invoke(cli, ["check", "--config", str(path)])


def _deliver(tmp_path, at: datetime) -> None:
    store = SQLiteArticleStore(path=str(tmp_path / "s.db"))
    store.open({})
    store.record_empty_delivery(at=at)
    store.close()


def test_daily_says_nothing_about_a_schedule(tmp_path) -> None:
    result = _check(tmp_path)

    assert result.exit_code == 0
    assert "Delivery schedule" not in result.output


def test_weekly_before_any_delivery(tmp_path) -> None:
    result = _check(tmp_path, delivery_schedule="weekly", delivery_weekday="friday")

    assert result.exit_code == 0, result.output
    assert "Delivery schedule: weekly, every Friday, at 00:00 UTC." in result.output
    assert "Next delivery: the next run (nothing has been delivered yet)." in result.output


def test_monthly_with_a_recent_delivery_shows_the_next_date(tmp_path) -> None:
    now = datetime.now(timezone.utc)
    _deliver(tmp_path, now)

    result = _check(tmp_path, delivery_schedule="monthly", delivery_day=15)

    assert "Delivery schedule: monthly, on day 15 of every month, at 00:00 UTC." in result.output
    assert f"(last delivered {now:%Y-%m-%d})" in result.output
    [line] = [l for l in result.output.splitlines() if l.startswith("Next delivery: ")]
    shown = datetime.strptime(line.split()[2], "%Y-%m-%d").replace(tzinfo=timezone.utc)
    assert shown.day == 15 and now < shown <= now + timedelta(days=31)


def test_an_overdue_delivery_says_the_next_run_delivers(tmp_path) -> None:
    _deliver(tmp_path, datetime.now(timezone.utc) - timedelta(days=9))

    result = _check(tmp_path, delivery_schedule="weekly")

    assert "Next delivery: the next run (due since " in result.output


def test_check_creates_no_store(tmp_path) -> None:
    _check(tmp_path, delivery_schedule="weekly")

    assert not (tmp_path / "s.db").exists()


def test_check_changes_no_store(tmp_path) -> None:
    _deliver(tmp_path, datetime.now(timezone.utc))
    before = hashlib.sha256((tmp_path / "s.db").read_bytes()).hexdigest()

    _check(tmp_path, delivery_schedule="weekly")

    assert hashlib.sha256((tmp_path / "s.db").read_bytes()).hexdigest() == before


class TestReadLastDelivery:
    def test_a_missing_file_has_no_delivery(self, tmp_path) -> None:
        assert read_last_delivery(str(tmp_path / "none.db")) is None

    def test_a_version_two_store_is_read_from_its_runs(self, tmp_path) -> None:
        import sqlite3

        path = tmp_path / "v2.db"
        connection = sqlite3.connect(path)
        connection.executescript(
            "CREATE TABLE runs (id INTEGER PRIMARY KEY, delivered_at TEXT NOT NULL);"
            "INSERT INTO runs (delivered_at) VALUES ('2026-10-02T08:00:00+00:00');"
        )
        connection.close()

        assert read_last_delivery(str(path)) == datetime(2026, 10, 2, 8, tzinfo=timezone.utc)
        tables = sqlite3.connect(path).execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
        assert tables == [("runs",)]

    def test_an_unreadable_file_is_reported(self, tmp_path) -> None:
        path = tmp_path / "bad.db"
        path.write_text("not a database")

        from src.dailyscout.store.base import StoreError

        with pytest.raises(StoreError, match="Cannot read the article store"):
            read_last_delivery(str(path))

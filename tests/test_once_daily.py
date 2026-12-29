# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""One digest a day from frequent runs (ADR-0035, TASK-118, @AC-alert-8)."""

import json
from contextlib import ExitStack, contextmanager
from datetime import date, datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.config import _DEFAULT_CONFIG
from src.dailyscout.config_schema import validate
from src.dailyscout.schedule import (
    due_time,
    is_due,
    is_scheduled,
    latest_boundary,
    next_boundary,
    period_title,
)
from tests.test_impact_run import Harness, _article

AT_SEVEN = {"delivery_schedule": "once-daily", "delivery_hour": 7}
CLOCKS = ("pipeline", "impact", "alerts", "stakes", "store.sqlite", "store._sqlite_impact")


def at(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


@contextmanager
def clock(moment: datetime):
    """Every part of a run takes *moment* as now."""

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return moment.astimezone(tz) if tz else moment.replace(tzinfo=None)

    with ExitStack() as patches:
        for module in CLOCKS:
            patches.enter_context(patch(f"src.dailyscout.{module}.datetime", Frozen))
        yield


class TestWhenItIsDue:
    @pytest.mark.parametrize(
        ("now", "latest"),
        [
            ("2026-12-30T06:59:59", "2026-12-29T07:00:00"),
            ("2026-12-30T07:00:00", "2026-12-30T07:00:00"),
            ("2026-12-30T23:59:59", "2026-12-30T07:00:00"),
            ("2027-01-01T03:00:00", "2026-12-31T07:00:00"),
        ],
    )
    def test_the_boundary_is_the_hour_of_every_day(self, now, latest) -> None:
        assert latest_boundary(AT_SEVEN, at(now)) == at(latest)
        assert next_boundary(AT_SEVEN, at(now)) == at(latest) + timedelta(days=1)

    def test_the_hour_defaults_to_midnight(self) -> None:
        config = {"delivery_schedule": "once-daily"}
        assert latest_boundary(config, at("2026-12-30T00:30:00")) == at("2026-12-30")

    def test_the_hour_changes_no_other_schedule(self) -> None:
        for schedule in ("daily", "weekly", "monthly"):
            plain = {"delivery_schedule": schedule}
            now = at("2026-12-30T05:00:00")
            assert latest_boundary({**plain, "delivery_hour": 7}, now) == (
                latest_boundary(plain, now)
            )

    def test_due_once_and_later_when_a_run_was_missed(self) -> None:
        sent = at("2026-12-29T07:05:00")
        assert not is_due(AT_SEVEN, sent, at("2026-12-30T06:00:00"))
        assert is_due(AT_SEVEN, sent, at("2026-12-30T07:00:00"))
        assert is_due(AT_SEVEN, sent, at("2026-12-30T15:00:00"))
        assert is_scheduled(AT_SEVEN)

    def test_a_reader_is_told_the_hour(self) -> None:
        assert due_time(AT_SEVEN, at("2026-12-30T07:00:00")) == "2026-12-30 at 07:00 UTC"
        assert due_time({"delivery_schedule": "weekly"}, at("2026-12-28")) == "2026-12-28"


class TestTheTitle:
    @pytest.mark.parametrize("start", [date(2026, 12, 30), date(2026, 12, 29)])
    def test_it_reads_like_a_daily_digest(self, start) -> None:
        title = period_title(AT_SEVEN, start, date(2026, 12, 30))
        assert title == "Daily Scout digest — 30 December 2026"

    def test_after_missed_runs_it_names_the_days_covered(self) -> None:
        title = period_title(AT_SEVEN, date(2026, 12, 26), date(2026, 12, 30))
        assert title == "Daily Scout digest — 26–30 December 2026"


class Hourly(Harness):
    """Runs at a given time; keeps what each run sent."""

    def __init__(self, tmp_path) -> None:
        super().__init__(tmp_path)
        self.config |= {**AT_SEVEN, "top_n_stories": 50}
        self.sent: list[tuple[str, str, list[str], list[str]]] = []

    def run_at(self, moment: datetime, articles=(), accepts=True, **config) -> int:
        place = MagicMock()
        place.deliver.return_value = accepts
        with clock(moment):
            code = self.run(list(articles), delivery=place, **config)
        for call in place.format_briefing.call_args_list if accepts else ():
            briefing = call.args[0]
            self.sent.append(
                (
                    f"{moment:%d %H:%M}",
                    briefing.title.split(" — ")[0],
                    [i.effect for i in briefing.impacts],
                    sorted(a.title for a in briefing.articles),
                )
            )
        return code


@pytest.fixture()
def h(tmp_path) -> Hourly:
    harness = Hourly(tmp_path)
    harness.read("record_empty_delivery", at("2026-12-29T07:00:00"))
    return harness


class TestHourlyRuns:
    def test_a_day_of_them_makes_one_digest_and_prompt_alerts(self, h) -> None:
        """@AC-alert-8"""
        start = at("2026-12-29T08:05:00")
        for hour in range(24):
            # A feed keeps its items: every run fetches all that came so far.
            fetched = [
                _article(n, marks=("Clinic app",) if n in (3, 15) else ())
                for n in range(hour + 1)
            ]
            assert h.run_at(start + timedelta(hours=hour), fetched) == 0

        alerts = [s for s in h.sent if s[1] == "Daily Scout alert"]
        assert alerts == [
            ("29 11:05", "Daily Scout alert", ["By Story 3"], []),
            ("29 23:05", "Daily Scout alert", ["By Story 15"], []),
        ]
        [digest] = [s for s in h.sent if s[1] != "Daily Scout alert"]
        assert digest[:3] == ("30 07:05", "Daily Scout digest", [])
        told = {f"Story {n}" for n in range(24)} - {"Story 3", "Story 15"}
        assert digest[3] == sorted(told)

    def test_the_next_day_starts_a_new_period(self, h) -> None:
        h.run_at(at("2026-12-30T07:05:00"), [_article(1, marks=())])
        h.run_at(at("2026-12-30T08:05:00"), [_article(2, marks=())])
        h.run_at(at("2026-12-31T07:05:00"))
        assert [(s[0], s[3]) for s in h.sent] == [
            ("30 07:05", ["Story 1"]),
            ("31 07:05", ["Story 2"]),
        ]

    def test_a_missed_run_delays_the_digest_and_loses_nothing(self, h) -> None:
        h.run_at(at("2026-12-29T20:00:00"), [_article(1, marks=())])
        # The machine was off from the evening until the next afternoon.
        h.run_at(at("2026-12-30T15:00:00"), [_article(2, marks=())])
        assert [(s[0], s[3]) for s in h.sent] == [("30 15:00", ["Story 1", "Story 2"])]
        h.run_at(at("2026-12-30T16:00:00"), [_article(3, marks=())])
        assert len(h.sent) == 1

    def test_a_refused_digest_is_delivered_by_the_next_run(self, h) -> None:
        news = [_article(1, marks=())]
        assert h.run_at(at("2026-12-30T07:05:00"), news, accepts=False) == 1
        assert h.run_at(at("2026-12-30T08:05:00")) == 0
        assert [(s[0], s[3]) for s in h.sent] == [("30 08:05", ["Story 1"])]

    def test_without_stakes_it_is_an_ordinary_digest(self, h) -> None:
        h.run_at(at("2026-12-29T09:00:00"), [_article(1)], stakes=[])
        h.delivery.deliver.assert_not_called()
        h.run_at(at("2026-12-30T09:00:00"), [_article(2)], stakes=[])
        [(articles, title)] = [c.args for c in h.delivery.format_period_message.call_args_list]
        assert title == "Daily Scout digest — 30 December 2026"
        assert sorted(a.title for a in articles) == ["Story 1", "Story 2"]
        h.delivery.format_briefing.assert_not_called()

    def test_a_run_says_when_the_next_digest_is_due(self, h, caplog) -> None:
        caplog.set_level("INFO")
        h.run_at(at("2026-12-29T09:00:00"))
        assert "Next once-daily delivery is due on 2026-12-30 at 07:00 UTC." in caplog.text


class TestTheSetting:
    def test_daily_stays_the_default(self) -> None:
        assert _DEFAULT_CONFIG["delivery_schedule"] == "daily"
        assert _DEFAULT_CONFIG["delivery_hour"] == 0

    @pytest.mark.parametrize("hour", [0, 23])
    def test_valid_hours(self, hour) -> None:
        assert validate({"delivery_hour": hour}) == []

    @pytest.mark.parametrize("hour", [-1, 24, "7", True])
    def test_other_hours_are_refused_by_name(self, hour) -> None:
        [problem] = validate({"delivery_hour": hour})
        assert problem.startswith("delivery_hour: ")

    def test_check_states_it(self, tmp_path) -> None:
        path = tmp_path / "config.json"
        config = {"store_path": str(tmp_path / "s.db"), **AT_SEVEN}
        path.write_text(json.dumps(config))
        result = CliRunner().invoke(cli, ["check", "--config", str(path)])
        assert result.exit_code == 0, result.output
        assert (
            "Delivery schedule: once-daily, one digest a day, at 07:00 UTC."
            in result.output
        )

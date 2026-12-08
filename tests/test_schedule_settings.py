# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The schedule settings (TASK-054, ADR-0025 Configuration)."""

import json

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.config import _DEFAULT_CONFIG
from src.dailyscout.config_schema import SCHEDULES, WEEKDAYS, validate


def test_defaults_keep_the_daily_rhythm() -> None:
    assert _DEFAULT_CONFIG["delivery_schedule"] == "daily"
    assert _DEFAULT_CONFIG["delivery_weekday"] == "monday"
    assert _DEFAULT_CONFIG["delivery_day"] == 1
    assert _DEFAULT_CONFIG["collect_max_per_run"] == 30


@pytest.mark.parametrize("schedule", SCHEDULES)
def test_every_schedule_is_valid(schedule) -> None:
    assert validate({"delivery_schedule": schedule}) == []


@pytest.mark.parametrize("day", WEEKDAYS)
def test_every_weekday_is_valid(day) -> None:
    assert validate({"delivery_weekday": day}) == []


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("delivery_schedule", "fortnightly"),
        ("delivery_schedule", "Weekly"),
        ("delivery_weekday", "mon"),
        ("delivery_weekday", "Monday"),
    ],
)
def test_an_unknown_name_is_rejected_listing_the_names(key, value) -> None:
    [problem] = validate({key: value})
    assert problem.startswith(f"{key}: must be one of ")
    assert repr(value) in problem


@pytest.mark.parametrize("day", [0, 29, 31])
def test_delivery_day_is_one_to_twenty_eight(day) -> None:
    [problem] = validate({"delivery_day": day})
    assert problem.startswith("delivery_day: must be")


@pytest.mark.parametrize("day", [1, 28])
def test_delivery_day_bounds_are_valid(day) -> None:
    assert validate({"delivery_day": day}) == []


@pytest.mark.parametrize("value", [0, -1])
def test_collect_max_per_run_is_at_least_one(value) -> None:
    assert validate({"collect_max_per_run": value}) == [
        f"collect_max_per_run: must be >= 1, got {value}"
    ]


@pytest.mark.parametrize(
    ("key", "value"),
    [("delivery_schedule", 7), ("delivery_day", "1"), ("collect_max_per_run", True)],
)
def test_types_are_checked(key, value) -> None:
    [problem] = validate({key: value})
    assert problem.startswith(f"{key}: expected ")


def test_check_reports_them_with_the_others(tmp_path) -> None:
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps(
            {"delivery_schedule": "hourly", "delivery_day": 30, "top_n_stories": 0}
        )
    )

    result = CliRunner().invoke(cli, ["check", "--config", str(path)])

    assert result.exit_code == 1
    for key in ("delivery_schedule", "delivery_day", "top_n_stories"):
        assert key in result.output

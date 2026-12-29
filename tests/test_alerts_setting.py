# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The ``alerts`` setting: its rules, and what `check` says of it (ADR-0035)."""

import json

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.config_schema import required_credentials, validate
from tests.test_impact_run import CLINIC

ELSEWHERE = {"alerts": {"delivery_platform": "teams"}}


class TestTheSetting:
    @pytest.mark.parametrize(
        "alerts", [{}, {"max_per_day": 0}, {"max_per_day": 20, "delivery_platform": "x"}]
    )
    def test_valid(self, alerts) -> None:
        assert validate({"alerts": alerts}) == []

    @pytest.mark.parametrize(
        ("alerts", "problem"),
        [
            ({"max_per_day": -1}, "alerts.max_per_day: must be between 0 and 20, got -1"),
            ({"max_per_day": 21}, "alerts.max_per_day: must be between 0 and 20, got 21"),
            ({"max_per_day": True}, "alerts.max_per_day: expected int, got bool"),
            ({"max_per_day": "3"}, "alerts.max_per_day: expected int, got str"),
            ({"delivery_platform": ""}, "alerts.delivery_platform: must not be empty"),
            (
                {"delivery_platform": 1},
                "alerts.delivery_platform: expected a string, got int",
            ),
            (
                {"max_a_day": 1},
                "alerts.max_a_day: unknown field. Expected one of: max_per_day, "
                "delivery_platform",
            ),
        ],
    )
    def test_each_problem_is_named(self, alerts, problem) -> None:
        assert validate({"alerts": alerts}) == [problem]

    def test_the_credentials_it_needs_are_listed_only_when_used(self) -> None:
        config = {"stakes": [CLINIC], **ELSEWHERE}
        assert required_credentials(config)["alerts:teams"] == ["TEAMS_WEBHOOK_URL"]
        for unused in (
            {**config, "stakes": []},
            {**config, "delivery_platform": "teams"},
            {**config, "alerts": {"max_per_day": 0, "delivery_platform": "teams"}},
        ):
            assert not [k for k in required_credentials(unused) if k.startswith("alerts")]

    @pytest.mark.parametrize(
        ("alerts", "line"),
        [
            ({}, "Alerts: at most 3 in 24 hours, to slack."),
            (
                {"max_per_day": 1, "delivery_platform": "teams"},
                "Alerts: at most 1 in 24 hours, to teams.",
            ),
            ({"max_per_day": 0}, "Alerts: off. Every impact waits for the digest."),
        ],
    )
    def test_check_says_how_often_and_where(self, tmp_path, alerts, line) -> None:
        assert line in _check(tmp_path, {"stakes": [CLINIC], "alerts": alerts})

    def test_check_names_a_platform_that_does_not_exist(self, tmp_path) -> None:
        config = {"stakes": [CLINIC], "alerts": {"delivery_platform": "pager"}}
        out = _check(tmp_path, config, code=1)
        assert "alerts.delivery_platform: " in out and "pager" in out


def _check(tmp_path, config: dict, code: int = 0) -> str:
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    result = CliRunner().invoke(cli, ["check", "--config", str(path)])
    assert result.exit_code == code, result.output
    return result.output

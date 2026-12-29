# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The ``stakes`` setting (ADR-0034, TASK-111; @AC-impact-7, @AC-impact-8)."""

import json
import logging
from datetime import date

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.config import ConfigError, load_config
from src.dailyscout.config_schema import validate, validate_stakes
from src.dailyscout.models import Stake
from src.dailyscout.pipeline import main
from src.dailyscout.stakes import resolve_stakes

CLINIC = {
    "name": "Clinic app",
    "about": "A telemedicine app for small clinics",
    "depends_on": ["Medical device rules", "Example Payments"],
    "changes_if": ["a new certification duty"],
    "until": "2027-06-30",
}
PRIVATE = "a very private plan"


def _config(tmp_path, **settings) -> str:
    path = tmp_path / "config.json"
    path.write_text(json.dumps(settings))
    return str(path)


class TestValidation:
    def test_a_full_and_a_minimal_stake_are_valid(self) -> None:
        minimal = {"name": "Moving house", "about": "Buying a flat"}
        assert validate({"stakes": [CLINIC, minimal]}) == []

    def test_no_stakes_is_valid(self) -> None:
        assert validate({"stakes": []}) == []

    @pytest.mark.parametrize(
        ("change", "problem"),
        [
            ({"name": None}, "stakes[0].name: expected a string, got NoneType"),
            ({"name": "  "}, "stakes[0].name: must not be empty"),
            ({"name": "n" * 61}, "stakes[0].name: at most 60 characters, got 61"),
            ({"about": ""}, "stakes[0] (Clinic app).about: must not be empty"),
            (
                {"about": "a" * 301},
                "stakes[0] (Clinic app).about: at most 300 characters, got 301",
            ),
            (
                {"depends_on": "Stripe"},
                "stakes[0] (Clinic app).depends_on: expected a list of strings, got str",
            ),
            (
                {"depends_on": ["x"] * 11},
                "stakes[0] (Clinic app).depends_on: at most 10 items, got 11",
            ),
            (
                {"changes_if": ["ok", "x" * 81]},
                "stakes[0] (Clinic app).changes_if[1]: at most 80 characters, got 81",
            ),
            (
                {"changes_if": [""]},
                "stakes[0] (Clinic app).changes_if[0]: must not be empty",
            ),
            (
                {"until": "30.06.2027"},
                "stakes[0] (Clinic app).until: expected a date such as 2027-06-30",
            ),
            (
                {"until": "2027-02-30"},
                "stakes[0] (Clinic app).until: expected a date such as 2027-06-30",
            ),
            (
                {"until": "2027-W26-3"},
                "stakes[0] (Clinic app).until: expected a date such as 2027-06-30",
            ),
            (
                {"depend_on": []},
                "stakes[0] (Clinic app).depend_on: unknown field. Expected one of: "
                "name, about, depends_on, changes_if, until",
            ),
        ],
    )
    def test_a_problem_names_the_stake_and_the_field(self, change, problem) -> None:
        """@AC-impact-7"""
        assert validate_stakes([{**CLINIC, **change}]) == [problem]

    def test_a_missing_name_and_about_are_both_reported(self) -> None:
        """@AC-impact-7"""
        assert validate_stakes([{}]) == [
            "stakes[0].name: required but missing",
            "stakes[0].about: required but missing",
        ]

    def test_names_are_unique_ignoring_case_and_spacing(self) -> None:
        [problem] = validate_stakes([CLINIC, {**CLINIC, "name": "CLINIC  APP"}])
        assert problem.startswith(
            "stakes[1] (CLINIC APP).name: already used by stakes[0]"
        )

    def test_ten_stakes_at_most(self) -> None:
        many = [{**CLINIC, "name": f"Stake {n}"} for n in range(11)]
        assert validate_stakes(many) == ["stakes: at most 10, got 11"]
        assert validate_stakes(many[:10]) == []

    def test_an_entry_that_is_not_an_object(self) -> None:
        assert validate_stakes(["Clinic"]) == ["stakes[0]: expected an object, got str"]

    def test_no_problem_repeats_private_text(self) -> None:
        long = PRIVATE * 40
        problems = validate_stakes(
            [{"name": "A", "about": long, "depends_on": [long], "until": PRIVATE}]
        )
        assert len(problems) == 3
        assert not any(PRIVATE in problem for problem in problems)

    def test_the_judging_limit_is_at_least_one(self) -> None:
        assert validate({"impact_max_per_run": 0}) == [
            "impact_max_per_run: must be >= 1, got 0"
        ]


class TestStakesFile:
    def test_a_path_is_replaced_by_the_list_in_the_file(self, tmp_path) -> None:
        stakes = tmp_path / "stakes.json"
        stakes.write_text(json.dumps([CLINIC]), encoding="utf-8")
        config = load_config(_config(tmp_path, stakes=str(stakes)))
        assert config["stakes"] == [CLINIC]

    def test_a_stake_in_the_file_is_validated(self, tmp_path) -> None:
        stakes = tmp_path / "stakes.json"
        stakes.write_text('[{"name": "Clinic app"}]')
        with pytest.raises(ConfigError) as error:
            load_config(_config(tmp_path, stakes=str(stakes)))
        assert error.value.problems == [
            "stakes[0] (Clinic app).about: required but missing"
        ]

    @pytest.mark.parametrize(
        ("content", "problem"),
        [
            (None, "no such file"),
            ("{not json", "is not a readable JSON file"),
            ('{"name": "x"}', "must hold a list, got dict"),
        ],
    )
    def test_a_file_that_cannot_be_used_is_a_problem(
        self, tmp_path, content, problem
    ) -> None:
        stakes = tmp_path / "stakes.json"
        if content is not None:
            stakes.write_text(content)
        with pytest.raises(ConfigError) as error:
            load_config(_config(tmp_path, stakes=str(stakes)))
        [found] = error.value.problems
        assert found.startswith("stakes: ") and problem in found


class TestResolution:
    def test_a_stake_is_read_as_declared_on_one_line_each(self) -> None:
        entry = {**CLINIC, "about": " A telemedicine\napp  for small clinics "}
        assert resolve_stakes({"stakes": [entry]}, date(2026, 12, 25)) == (
            [
                Stake(
                    name="Clinic app",
                    about="A telemedicine app for small clinics",
                    depends_on=("Medical device rules", "Example Payments"),
                    changes_if=("a new certification duty",),
                    until=date(2027, 6, 30),
                )
            ],
            [],
        )

    def test_no_stakes(self) -> None:
        assert resolve_stakes({}) == ([], [])

    def test_the_last_day_is_watched_and_the_next_is_not(self) -> None:
        """@AC-impact-8"""
        config = {"stakes": [CLINIC]}
        assert len(resolve_stakes(config, date(2027, 6, 30))[0]) == 1
        watched, [ended] = resolve_stakes(config, date(2027, 7, 1))
        assert watched == []
        assert "'Clinic app' ended on 2027-06-30" in ended


ENDED = {"name": "Old plan", "about": PRIVATE, "until": "2020-01-31"}


def test_check_lists_the_names_and_nothing_else(tmp_path) -> None:
    kept = {"name": "Moving house", "about": PRIVATE, "depends_on": [PRIVATE]}
    path = _config(tmp_path, stakes=[{**CLINIC, "until": "2999-01-31"}, kept, ENDED])
    result = CliRunner().invoke(cli, ["check", "--config", path])
    assert result.exit_code == 0
    assert (
        "Stakes watched: 2.\n  Clinic app, until 2999-01-31\n  Moving house\n"
        "! The stake 'Old plan' ended on 2020-01-31" in result.output
    )
    assert PRIVATE not in result.output


def test_check_does_not_mention_stakes_when_there_are_none(tmp_path) -> None:
    result = CliRunner().invoke(cli, ["check", "--config", _config(tmp_path)])
    assert result.exit_code == 0 and "takes" not in result.output


def test_a_malformed_stake_stops_a_run_before_an_adapter_is_built(
    tmp_path, monkeypatch, caplog
) -> None:
    """@AC-impact-7"""

    def never(config):
        raise AssertionError("an adapter was built")

    monkeypatch.setattr("src.dailyscout.pipeline.create_source", never)
    assert main(_config(tmp_path, stakes=[{"about": "No name"}])) == 1
    assert "stakes[0].name: required but missing" in caplog.text


def test_a_run_says_a_stake_has_ended_without_its_details(
    tmp_path, monkeypatch, caplog
) -> None:
    """@AC-impact-8"""
    from src.dailyscout.plugins import MissingCredentialError

    def stop(config):
        raise MissingCredentialError("stop here")

    monkeypatch.setattr("src.dailyscout.pipeline.create_source", stop)
    with caplog.at_level(logging.DEBUG):
        main(_config(tmp_path, stakes=[ENDED]))
    assert "'Old plan' ended on 2020-01-31" in caplog.text
    assert PRIVATE not in caplog.text

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for configuration validation (TASK-006)."""

import json
import logging

import pytest

from src.dailyscout.config import ConfigError, _DEFAULT_CONFIG, load_config
from src.dailyscout.config_schema import (
    SCHEMA,
    required_credentials,
    strip_documentation_keys,
    validate,
)


class TestSchemaCoverage:
    def test_every_default_key_is_in_the_schema(self) -> None:
        """A default with no contract is a key nothing validates."""
        missing = set(_DEFAULT_CONFIG) - set(SCHEMA)
        assert not missing, f"defaults absent from the schema: {sorted(missing)}"

    def test_defaults_are_themselves_valid(self) -> None:
        """The shipped defaults must satisfy the contract they define."""
        assert validate(_DEFAULT_CONFIG) == []

    def test_example_config_is_valid(self) -> None:
        """config.example.json is what users copy; it must pass its own rules."""
        with open("config.example.json") as handle:
            example = json.load(handle)
        assert validate(strip_documentation_keys(example)) == []


class TestValidation:
    def test_valid_config_has_no_problems(self) -> None:
        assert validate({"top_n_stories": 5, "model": "x"}) == []

    def test_wrong_type_is_reported_with_the_key(self) -> None:
        problems = validate({"top_n_stories": "ten"})
        assert len(problems) == 1
        assert "top_n_stories" in problems[0] and "str" in problems[0]

    def test_below_minimum_is_reported(self) -> None:
        assert "must be >= 1" in validate({"batch_size": 0})[0]

    def test_above_maximum_is_reported(self) -> None:
        assert "must be <= 10" in validate({"min_relevance_score": 99})[0]

    def test_empty_string_is_reported(self) -> None:
        assert "must not be empty" in validate({"llm_provider": "   "})[0]

    def test_boolean_is_not_accepted_as_an_int(self) -> None:
        """bool subclasses int in Python; True as a story count is nonsense."""
        assert "boolean" in validate({"top_n_stories": True})[0]

    def test_float_is_accepted_for_batch_sleep_seconds(self) -> None:
        assert validate({"batch_sleep_seconds": 1.5}) == []
        assert validate({"batch_sleep_seconds": 2}) == []

    def test_every_problem_is_reported_not_just_the_first(self) -> None:
        """TASK-007 criterion: a user must be able to fix everything in one pass."""
        problems = validate(
            {"top_n_stories": "ten", "batch_size": 0, "min_relevance_score": 99}
        )
        assert len(problems) == 3
        assert {p.split(":")[0] for p in problems} == {
            "top_n_stories",
            "batch_size",
            "min_relevance_score",
        }

    def test_unknown_key_warns_rather_than_failing(self, caplog) -> None:
        """Recorded decision: unknown keys warn, so a config for a newer
        version or a third-party adapter's own settings still loads."""
        with caplog.at_level(logging.WARNING):
            problems = validate({"totally_made_up": 1})
        assert problems == []
        assert "totally_made_up" in caplog.text

    def test_adapter_names_are_not_constrained_by_the_schema(self) -> None:
        """The registry owns that vocabulary — a plugin may register any name."""
        assert validate({"llm_provider": "some-third-party-adapter"}) == []


class TestDocumentationKeys:
    def test_underscore_keys_are_stripped(self) -> None:
        cleaned = strip_documentation_keys({"_comment": "x", "top_n_stories": 5})
        assert cleaned == {"top_n_stories": 5}

    def test_documentation_keys_do_not_reach_the_runtime_config(self, tmp_path) -> None:
        """technical-spec §9.9: they previously flowed through the merge."""
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"_comment": "notes", "top_n_stories": 3}))

        resolved = load_config(str(path))

        assert resolved["top_n_stories"] == 3
        assert not [k for k in resolved if k.startswith("_")]


class TestLoadConfigValidation:
    def test_invalid_config_raises_before_anything_else(self, tmp_path) -> None:
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"batch_size": -1}))

        with pytest.raises(ConfigError) as excinfo:
            load_config(str(path))

        assert "batch_size" in str(excinfo.value)
        assert str(path) in str(excinfo.value)

    def test_error_carries_every_problem(self, tmp_path) -> None:
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"batch_size": -1, "top_n_stories": "x"}))

        with pytest.raises(ConfigError) as excinfo:
            load_config(str(path))

        assert len(excinfo.value.problems) == 2

    def test_absent_config_still_yields_working_defaults(
        self, tmp_path, monkeypatch
    ) -> None:
        """TASK-006 criterion: no config must keep working exactly as before."""
        monkeypatch.chdir(tmp_path)  # no config.json here, and none named
        assert load_config() == _DEFAULT_CONFIG

    def test_defaults_are_not_mutated(self, tmp_path, monkeypatch) -> None:
        monkeypatch.chdir(tmp_path)
        before = _DEFAULT_CONFIG.copy()
        load_config()
        assert _DEFAULT_CONFIG == before


class TestRequiredCredentials:
    def test_reports_names_for_the_resolved_adapters(self) -> None:
        required = required_credentials(
            {"llm_provider": "openai", "delivery_platform": "email"}
        )
        assert required["llm:openai"] == ["OPENAI_API_KEY"]
        assert "EMAIL_SMTP_HOST" in required["delivery:email"]

    def test_defaults_when_keys_are_absent(self) -> None:
        required = required_credentials({})
        assert required["llm:claude"] == ["ANTHROPIC_API_KEY"]
        assert required["delivery:slack"] == ["SLACK_WEBHOOK_URL"]

    def test_litellm_requires_nothing_of_its_own(self) -> None:
        assert required_credentials({"llm_provider": "litellm"})["llm:litellm"] == []

    def test_no_credential_value_is_ever_returned(self, monkeypatch) -> None:
        """Only names may be reported — this output is meant to be shareable."""
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-secret-value")
        flattened = str(required_credentials({}))
        assert "sk-secret-value" not in flattened


class TestProfileValidation:
    """TASK-020, @AC-context-6 — a malformed profile fails before anything runs."""

    def test_a_complete_profile_is_valid(self) -> None:
        profile = {
            "role": "Head of product",
            "sector": "European fintech",
            "region": "EMEA",
            "interests": ["open banking"],
            "ignore": ["crypto prices"],
            "watch": ["Revolut"],
        }
        assert validate({"profile": profile}) == []

    def test_every_field_is_optional(self) -> None:
        assert validate({"profile": {}}) == []
        assert validate({"profile": {"watch": ["Adyen"]}}) == []

    def test_profile_must_be_an_object(self) -> None:
        problems = validate({"profile": "fintech"})
        assert problems and problems[0].startswith("profile:")

    def test_unknown_field_is_an_error_not_a_warning(self) -> None:
        """A misspelt field would otherwise silently do nothing."""
        problems = validate({"profile": {"intrests": ["x"]}})
        assert problems == [
            "profile.intrests: unknown field. Expected one of: "
            "ignore, interests, region, role, sector, watch"
        ]

    def test_string_field_given_a_list(self) -> None:
        assert validate({"profile": {"role": ["a", "b"]}}) == [
            "profile.role: expected a string, got list"
        ]

    def test_list_field_given_a_string(self) -> None:
        """The most likely mistake: a comma-separated string where a list belongs."""
        assert validate({"profile": {"watch": "Revolut, Klarna"}}) == [
            "profile.watch: expected a list of strings, got str"
        ]

    def test_empty_and_non_string_list_items_are_named_by_index(self) -> None:
        problems = validate({"profile": {"interests": ["ok", "", 3]}})
        assert problems == [
            "profile.interests[1]: expected a non-empty string, got ''",
            "profile.interests[2]: expected a non-empty string, got 3",
        ]

    def test_every_profile_problem_is_reported_at_once(self) -> None:
        problems = validate({"profile": {"role": 1, "watch": "x", "bogus": True}})
        assert len(problems) == 3

    def test_unknown_top_level_keys_still_only_warn(self) -> None:
        """The stricter rule applies inside profile only."""
        assert validate({"something_new": 1}) == []

    def test_config_without_a_profile_is_unaffected(self) -> None:
        assert validate(dict(_DEFAULT_CONFIG)) == []


class TestHackerNewsSettings:
    """TASK-025, @AC-hn-6: the two ADR-0014 keys fail in check, naming the key."""

    def test_defaults_are_100_points_and_30_stories(self) -> None:
        assert _DEFAULT_CONFIG["hn_min_points"] == 100
        assert _DEFAULT_CONFIG["hn_max_stories"] == 30

    @pytest.mark.parametrize(
        "config",
        [
            {"hn_min_points": 0},
            {"hn_max_stories": 1},
            {"hn_max_stories": 1000},
            {"hn_min_points": 250, "hn_max_stories": 50},
        ],
    )
    def test_values_in_range_are_valid(self, config) -> None:
        assert validate(config) == []

    @pytest.mark.parametrize(
        ("config", "message"),
        [
            ({"hn_min_points": "100"}, "hn_min_points"),
            ({"hn_min_points": -1}, "must be >= 0"),
            ({"hn_min_points": True}, "boolean"),
            ({"hn_max_stories": 0}, "must be >= 1"),
            ({"hn_max_stories": 1001}, "must be <= 1000"),
            ({"hn_max_stories": 2.5}, "hn_max_stories"),
        ],
    )
    def test_a_bad_value_is_reported_naming_the_key(self, config, message) -> None:
        problems = validate(config)
        assert len(problems) == 1
        assert message in problems[0]
        assert next(iter(config)) in problems[0]

    def test_reported_alongside_every_other_problem(self) -> None:
        assert (
            len(validate({"hn_min_points": "x", "hn_max_stories": 0, "batch_size": 0}))
            == 3
        )

    def test_inert_keys_are_accepted_with_another_source(self) -> None:
        assert validate({"source": "rss", "hn_min_points": 10}) == []


class TestSourceList:
    """TASK-029, @AC-sources-5 and @AC-sources-6: source is a name or a list of names."""

    def test_a_single_name_is_valid_as_before(self) -> None:
        assert validate({"source": "rss"}) == []

    def test_a_list_of_distinct_names_is_valid(self) -> None:
        assert validate({"source": ["rss", "hackernews"]}) == []
        assert validate({"source": ["hackernews"]}) == []

    def test_an_empty_list_names_no_source(self) -> None:
        (problem,) = validate({"source": []})
        assert problem.startswith("source:") and "empty list" in problem

    @pytest.mark.parametrize(
        ("entry", "shown"), [("", "''"), ("  ", "'  '"), (3, "3"), (None, "None")]
    )
    def test_a_bad_entry_is_named_by_index(self, entry, shown) -> None:
        (problem,) = validate({"source": ["rss", entry]})
        assert problem == f"source[1]: expected a non-empty string, got {shown}"

    def test_a_repeated_name_is_named_by_index(self) -> None:
        (problem,) = validate({"source": ["rss", "hackernews", "rss"]})
        assert problem == "source[2]: 'rss' is listed more than once"

    def test_every_bad_entry_is_reported_at_once(self) -> None:
        assert len(validate({"source": ["", "rss", "rss", 1]})) == 3

    def test_another_type_is_still_rejected(self) -> None:
        (problem,) = validate({"source": {"name": "rss"}})
        assert problem.startswith("source: expected str or list")

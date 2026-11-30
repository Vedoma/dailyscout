# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The knowledge-base settings (TASK-038, ADR-0023 Configuration)."""

import json

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.config import _DEFAULT_CONFIG
from src.dailyscout.config_schema import validate


class TestDefaults:
    def test_thresholds_default_to_three_and_three_hundred(self) -> None:
        assert _DEFAULT_CONFIG["kb_min_mentions"] == 3
        assert _DEFAULT_CONFIG["kb_max_articles_per_build"] == 300

    def test_kb_path_has_no_fixed_default(self) -> None:
        """It follows the store, so it cannot be a constant."""
        assert "kb_path" not in _DEFAULT_CONFIG


class TestValidation:
    @pytest.mark.parametrize("key", ["kb_min_mentions", "kb_max_articles_per_build"])
    @pytest.mark.parametrize("value", [0, -1])
    def test_counts_below_one_are_rejected(self, key, value) -> None:
        assert validate({key: value}) == [f"{key}: must be >= 1, got {value}"]

    @pytest.mark.parametrize("key", ["kb_min_mentions", "kb_max_articles_per_build"])
    @pytest.mark.parametrize("value", ["3", 2.5, True])
    def test_counts_must_be_integers(self, key, value) -> None:
        problems = validate({key: value})
        assert len(problems) == 1 and problems[0].startswith(f"{key}: expected int")

    def test_one_is_the_smallest_valid_count(self) -> None:
        assert validate({"kb_min_mentions": 1, "kb_max_articles_per_build": 1}) == []

    @pytest.mark.parametrize("value", ["", "   "])
    def test_kb_path_must_not_be_empty(self, value) -> None:
        assert validate({"kb_path": value}) == ["kb_path: must not be empty"]

    def test_kb_path_must_be_a_string(self) -> None:
        problems = validate({"kb_path": 7})
        assert len(problems) == 1 and problems[0].startswith("kb_path: expected str")


class TestCheck:
    def test_check_reports_kb_problems_with_the_others(self, tmp_path) -> None:
        path = tmp_path / "config.json"
        path.write_text(
            json.dumps({"kb_min_mentions": 0, "kb_path": "", "top_n_stories": 0})
        )

        result = CliRunner().invoke(cli, ["check", "--config", str(path)])

        assert result.exit_code == 1
        for key in ("kb_min_mentions", "kb_path", "top_n_stories"):
            assert key in result.output

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The knowledge-base settings (TASK-038, ADR-0023 Configuration)."""

import json
import os

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.config import _DEFAULT_CONFIG
from src.dailyscout.config_schema import validate
from src.dailyscout.kb import resolve_kb_path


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


class TestResolveKbPath:
    def test_configured_path_wins(self, tmp_path) -> None:
        target = str(tmp_path / "kb")
        config = {"kb_path": target, "store_path": "/elsewhere/a.db"}
        assert resolve_kb_path(config) == target

    def test_configured_path_expands_the_home_directory(self) -> None:
        assert resolve_kb_path({"kb_path": "~/kb"}) == os.path.expanduser("~/kb")

    def test_unset_resolves_beside_the_store_file(self, tmp_path) -> None:
        store = tmp_path / "data" / "articles.db"
        assert resolve_kb_path({"store_path": str(store)}) == str(
            tmp_path / "data" / "knowledge-base"
        )

    def test_unset_follows_the_default_store_location(self, tmp_path, monkeypatch) -> None:
        monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
        assert resolve_kb_path({}) == str(tmp_path / "dailyscout" / "knowledge-base")

    def test_resolving_creates_nothing(self, tmp_path) -> None:
        resolve_kb_path({"store_path": str(tmp_path / "s" / "a.db")})
        assert list(tmp_path.iterdir()) == []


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

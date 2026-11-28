# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for article text for summaries (ADR-0017)."""

import json
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from src.dailyscout import article_text
from src.dailyscout.cli import cli
from src.dailyscout.config import _DEFAULT_CONFIG
from src.dailyscout.config_schema import validate


@pytest.fixture
def extra_missing(monkeypatch):
    """Pretend the fulltext extra is not installed."""
    real = article_text.importlib.util.find_spec
    monkeypatch.setattr(
        article_text.importlib.util,
        "find_spec",
        lambda name, *a: None if name == "trafilatura" else real(name, *a),
    )


class TestSettings:
    """TASK-033: two keys, validated like every other."""

    def test_defaults_are_off_and_4000_characters(self):
        assert _DEFAULT_CONFIG["fetch_article_text"] is False
        assert _DEFAULT_CONFIG["article_text_max_chars"] == 4000

    @pytest.mark.parametrize(
        "config",
        [
            {"fetch_article_text": True},
            {"article_text_max_chars": 500},
            {"article_text_max_chars": 20000},
        ],
    )
    def test_values_in_range_are_valid(self, config):
        assert validate(config) == []

    @pytest.mark.parametrize(
        ("config", "message"),
        [
            ({"fetch_article_text": "yes"}, "fetch_article_text: expected bool"),
            ({"fetch_article_text": 1}, "fetch_article_text: expected bool"),
            ({"article_text_max_chars": 499}, "must be >= 500"),
            ({"article_text_max_chars": 20001}, "must be <= 20000"),
            ({"article_text_max_chars": True}, "boolean"),
        ],
    )
    def test_a_bad_value_is_reported_naming_the_key(self, config, message):
        (problem,) = validate(config)
        assert message in problem


class TestMissingExtra:
    """@AC-fulltext-6: reported before any work; @AC-fulltext-3: off means unchecked."""

    def test_off_never_asks_for_the_extra(self, extra_missing):
        assert article_text.missing_extra({"fetch_article_text": False}) is None
        assert article_text.missing_extra({}) is None

    def test_on_without_the_extra_names_it(self, extra_missing):
        problem = article_text.missing_extra({"fetch_article_text": True})
        assert 'pip install "dailyscout[fulltext]"' in problem
        assert problem.startswith("fetch_article_text:")

    def test_on_with_the_extra_is_fine(self):
        assert article_text.missing_extra({"fetch_article_text": True}) is None

    def test_check_reports_it(self, tmp_path, extra_missing):
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"fetch_article_text": True}))
        result = CliRunner().invoke(cli, ["check", "--config", str(path)])
        assert result.exit_code == 1
        assert "dailyscout[fulltext]" in result.output

    def test_run_refuses_before_any_source_is_built(
        self, tmp_path, extra_missing, caplog
    ):
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"fetch_article_text": True}))
        with patch("src.dailyscout.pipeline.create_source") as create_source:
            from src.dailyscout.pipeline import main

            assert main(config_path=str(path)) == 1
        create_source.assert_not_called()
        assert "dailyscout[fulltext]" in caplog.text

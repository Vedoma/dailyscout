# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The asking setting (TASK-045, ADR-0024 Interfaces and configuration)."""

import json

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.config import _DEFAULT_CONFIG
from src.dailyscout.config_schema import validate


def test_defaults_to_thirty() -> None:
    """Thirty since ADR-0032, as an answer may cover several areas."""
    assert _DEFAULT_CONFIG["kb_ask_max_articles"] == 30


@pytest.mark.parametrize("value", [0, -3])
def test_below_one_is_rejected(value) -> None:
    assert validate({"kb_ask_max_articles": value}) == [
        f"kb_ask_max_articles: must be >= 1, got {value}"
    ]


@pytest.mark.parametrize("value", ["20", 2.5, True, None])
def test_must_be_an_integer(value) -> None:
    problems = validate({"kb_ask_max_articles": value})
    assert len(problems) == 1
    assert problems[0].startswith("kb_ask_max_articles: expected int")


def test_one_is_valid() -> None:
    assert validate({"kb_ask_max_articles": 1}) == []


def test_check_reports_it_with_the_others(tmp_path) -> None:
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"kb_ask_max_articles": 0, "top_n_stories": 0}))

    result = CliRunner().invoke(cli, ["check", "--config", str(path)])

    assert result.exit_code == 1
    assert "kb_ask_max_articles" in result.output
    assert "top_n_stories" in result.output

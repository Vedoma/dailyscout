# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The YouTube settings (TASK-073, ADR-0027 YouTube)."""

import json
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.config import _DEFAULT_CONFIG
from src.dailyscout.config_schema import required_credentials, validate
from src.dailyscout.video import MISSING_EXTRA, missing_extra

ON = {"youtube_video_analysis": True, "youtube_video_model": "gemini-x"}


def test_analysis_is_off_by_default_and_names_no_model() -> None:
    assert _DEFAULT_CONFIG["youtube_video_analysis"] is False
    assert _DEFAULT_CONFIG["youtube_max_videos_per_run"] == 3
    assert "youtube_video_model" not in _DEFAULT_CONFIG


def test_a_complete_configuration_is_valid() -> None:
    assert validate({**ON, "youtube_max_videos_per_run": 1}) == []


def test_analysis_without_a_model_is_a_problem() -> None:
    [problem] = validate({"youtube_video_analysis": True})

    assert problem.startswith("youtube_video_model: required when youtube_video_analysis is on")


def test_a_model_without_analysis_is_fine() -> None:
    assert validate({"youtube_video_model": "gemini-x"}) == []


@pytest.mark.parametrize(
    ("key", "value", "start"),
    [
        ("youtube_video_analysis", "yes", "youtube_video_analysis: expected bool"),
        ("youtube_video_model", "", "youtube_video_model: must not be empty"),
        ("youtube_max_videos_per_run", 0, "youtube_max_videos_per_run: must be >= 1"),
        ("youtube_max_videos_per_run", True, "youtube_max_videos_per_run: expected int"),
    ],
)
def test_each_value_is_checked(key, value, start) -> None:
    problems = validate({key: value})
    assert any(p.startswith(start) for p in problems), problems


def test_analysis_needs_the_gemini_key_whatever_the_provider() -> None:
    credentials = required_credentials({**ON, "llm_provider": "claude"})

    assert credentials["video:gemini"] == ["GOOGLE_API_KEY"]
    assert "video:gemini" not in required_credentials({})


def test_a_missing_gemini_extra_is_named() -> None:
    with patch("importlib.util.find_spec", return_value=None):
        assert missing_extra(ON) == MISSING_EXTRA
        assert missing_extra({}) is None


def test_check_reports_both(tmp_path) -> None:
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"youtube_video_analysis": True}))

    result = CliRunner().invoke(cli, ["check", "--config", str(path)])

    assert result.exit_code == 1
    assert "youtube_video_model: required" in result.output


def test_check_lists_the_key(tmp_path) -> None:
    path = tmp_path / "config.json"
    path.write_text(json.dumps(ON))

    with patch("src.dailyscout.video.missing_extra", return_value=None):
        result = CliRunner().invoke(cli, ["check", "--config", str(path)])

    assert "video:gemini" in result.output and "GOOGLE_API_KEY" in result.output


def test_a_run_refuses_before_fetching_without_the_extra(tmp_path, caplog) -> None:
    with (
        patch("src.dailyscout.pipeline.load_config", return_value={**ON, "store_path": str(tmp_path / "s.db")}),
        patch("src.dailyscout.video.importlib.util.find_spec", return_value=None),
        patch("src.dailyscout.pipeline.create_source") as create_source,
    ):
        from src.dailyscout.pipeline import main

        assert main() == 1

    create_source.assert_not_called()
    assert "dailyscout[gemini]" in caplog.text

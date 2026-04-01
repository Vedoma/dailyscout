# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for src/dailyscout/cli.py."""

import json
import os
from unittest.mock import patch

from click.testing import CliRunner

from src.dailyscout.cli import cli


class TestRunCommand:
    def test_dry_run_exits_0(self):
        runner = CliRunner()
        with patch("src.dailyscout.cli.pipeline_main", return_value=0) as mock_main:
            result = runner.invoke(cli, ["run", "--dry-run"])
        assert result.exit_code == 0
        mock_main.assert_called_once_with(config_path=None, dry_run=True, verbose=False)

    def test_verbose_flag_passed(self):
        runner = CliRunner()
        with patch("src.dailyscout.cli.pipeline_main", return_value=0) as mock_main:
            result = runner.invoke(cli, ["run", "--verbose"])
        assert result.exit_code == 0
        mock_main.assert_called_once_with(config_path=None, dry_run=False, verbose=True)

    def test_config_flag_passed(self, tmp_path):
        runner = CliRunner()
        cfg = str(tmp_path / "my.json")
        with patch("src.dailyscout.cli.pipeline_main", return_value=0) as mock_main:
            result = runner.invoke(cli, ["run", "--config", cfg])
        assert result.exit_code == 0
        mock_main.assert_called_once_with(config_path=cfg, dry_run=False, verbose=False)

    def test_env_var_config_used_when_no_flag(self, monkeypatch):
        runner = CliRunner()
        monkeypatch.setenv("DAILYSCOUT_CONFIG", "/env/path/config.json")
        with patch("src.dailyscout.cli.pipeline_main", return_value=0) as mock_main:
            result = runner.invoke(cli, ["run"])
        assert result.exit_code == 0
        mock_main.assert_called_once_with(
            config_path="/env/path/config.json", dry_run=False, verbose=False
        )

    def test_flag_overrides_env_var(self, monkeypatch, tmp_path):
        runner = CliRunner()
        flag_path = str(tmp_path / "flag.json")
        monkeypatch.setenv("DAILYSCOUT_CONFIG", "/env/path/config.json")
        with patch("src.dailyscout.cli.pipeline_main", return_value=0) as mock_main:
            result = runner.invoke(cli, ["run", "--config", flag_path])
        assert result.exit_code == 0
        mock_main.assert_called_once_with(
            config_path=flag_path, dry_run=False, verbose=False
        )

    def test_pipeline_failure_propagates_exit_code(self):
        runner = CliRunner()
        with patch("src.dailyscout.cli.pipeline_main", return_value=1):
            result = runner.invoke(cli, ["run", "--dry-run"])
        assert result.exit_code == 1


class TestInitCommand:
    def test_creates_config_json(self, tmp_path):
        runner = CliRunner()
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(cli, ["init"])
            assert result.exit_code == 0
            assert "Created config.json" in result.output
            assert os.path.exists("config.json")
            with open("config.json") as f:
                data = json.load(f)
            assert "llm_provider" in data

    def test_skips_if_config_json_exists(self, tmp_path):
        runner = CliRunner()
        with runner.isolated_filesystem(temp_dir=tmp_path):
            # Pre-create config.json
            with open("config.json", "w") as f:
                f.write("{}")
            result = runner.invoke(cli, ["init"])

        assert result.exit_code == 0
        assert "already exists" in result.output

    def test_help_text_visible(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "run" in result.output
        assert "init" in result.output

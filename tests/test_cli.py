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


class TestCheckCommand:
    """TASK-007: validate a config without running the pipeline."""

    def test_valid_config_exits_zero(self, tmp_path):
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"top_n_stories": 3}))

        result = CliRunner().invoke(cli, ["check", "--config", str(path)])

        assert result.exit_code == 0
        assert "valid" in result.output

    def test_invalid_config_exits_non_zero_and_names_every_problem(self, tmp_path):
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"batch_size": 0, "top_n_stories": "x"}))

        result = CliRunner().invoke(cli, ["check", "--config", str(path)])

        assert result.exit_code == 1
        assert "batch_size" in result.output
        assert "top_n_stories" in result.output

    def test_unknown_adapter_name_is_caught(self, tmp_path):
        """Validated against the registry, so a plugin name is accepted too."""
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"llm_provider": "clade"}))

        result = CliRunner().invoke(cli, ["check", "--config", str(path)])

        assert result.exit_code == 1
        assert "clade" in result.output

    def test_malformed_json_is_reported_clearly(self, tmp_path):
        path = tmp_path / "config.json"
        path.write_text("{not json")

        result = CliRunner().invoke(cli, ["check", "--config", str(path)])

        assert result.exit_code == 1
        assert "not valid JSON" in result.output

    def test_reports_required_credentials_by_name(self, tmp_path):
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"llm_provider": "openai", "delivery_platform": "teams"}))

        result = CliRunner().invoke(cli, ["check", "--config", str(path)])

        assert result.exit_code == 0
        assert "OPENAI_API_KEY" in result.output
        assert "TEAMS_WEBHOOK_URL" in result.output

    def test_never_prints_a_credential_value(self, tmp_path, monkeypatch):
        """The output is meant to be safe to paste into an issue."""
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-super-secret")
        path = tmp_path / "config.json"
        path.write_text(json.dumps({}))

        result = CliRunner().invoke(cli, ["check", "--config", str(path)])

        assert "sk-super-secret" not in result.output
        assert "[set]" in result.output

    def test_makes_no_network_call(self, tmp_path):
        """Checking a config must never contact a provider."""
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"llm_provider": "claude"}))

        with patch("socket.socket") as sock:
            result = CliRunner().invoke(cli, ["check", "--config", str(path)])

        assert result.exit_code == 0
        sock.assert_not_called()

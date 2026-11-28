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

    def test_an_unknown_store_is_caught(self, tmp_path):
        """#189: store was the one registry-resolved key check skipped."""
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"store": "postgres"}))

        result = CliRunner().invoke(cli, ["check", "--config", str(path)])

        assert result.exit_code == 1
        assert "store: Unknown store adapter 'postgres'" in result.output

    def test_schema_and_name_problems_are_reported_in_one_run(self, tmp_path):
        """#189: a schema problem no longer hides an unknown adapter name."""
        path = tmp_path / "config.json"
        path.write_text(
            json.dumps(
                {"top_n_stories": 0, "llm_provider": "clade", "store": "postgres"}
            )
        )

        result = CliRunner().invoke(cli, ["check", "--config", str(path)])

        assert result.exit_code == 1
        assert "3 problem(s)" in result.output
        for key in ("top_n_stories:", "llm_provider:", "store:"):
            assert key in result.output

    def test_a_key_with_the_wrong_type_is_reported_once(self, tmp_path):
        """The schema's type error stands alone; no second 'unknown adapter' line."""
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"delivery_platform": 5}))

        result = CliRunner().invoke(cli, ["check", "--config", str(path)])

        assert result.exit_code == 1
        assert result.output.count("delivery_platform:") == 1

    def test_malformed_json_is_reported_clearly(self, tmp_path):
        path = tmp_path / "config.json"
        path.write_text("{not json")

        result = CliRunner().invoke(cli, ["check", "--config", str(path)])

        assert result.exit_code == 1
        assert "not valid JSON" in result.output

    def test_reports_required_credentials_by_name(self, tmp_path):
        path = tmp_path / "config.json"
        path.write_text(
            json.dumps({"llm_provider": "openai", "delivery_platform": "teams"})
        )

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


class TestReportCommand:
    """TASK-018: report what was delivered over a past period."""

    @staticmethod
    def _seed(store_path, titles_and_ages):
        """Record deliveries at chosen ages, so windows can be exercised."""
        from datetime import datetime, timedelta, timezone

        from src.dailyscout.models import NewsArticle
        from src.dailyscout.store.sqlite import SQLiteArticleStore

        store = SQLiteArticleStore(path=store_path)
        store.open({})
        now = datetime.now(timezone.utc)
        for title, days in titles_and_ages:
            article = NewsArticle(
                title=title,
                link=f"https://example.com/{title.lower()}",
                description="d",
                published="2026-09-01",
                source="Src",
                region="EMEA",
                relevance_score=8,
                category="Tech",
                summary=f"Summary of {title}",
            )
            store.record_delivery([article])
            store._require_connection().execute(
                "UPDATE delivered_articles SET delivered_at = ? WHERE link = ?",
                ((now - timedelta(days=days)).isoformat(), article.link),
            )
        store._require_connection().commit()
        store.close()

    def _config(self, tmp_path, **extra):
        store_path = str(tmp_path / "articles.db")
        cfg = tmp_path / "config.json"
        cfg.write_text(json.dumps({"store_path": store_path, **extra}))
        return str(cfg), store_path

    def test_reports_articles_in_the_window(self, tmp_path):
        """@AC-report-1."""
        cfg, store_path = self._config(tmp_path)
        self._seed(store_path, [("Inside", 3), ("Outside", 200)])

        result = CliRunner().invoke(cli, ["report", "--config", cfg, "--since", "30d"])

        assert result.exit_code == 0
        assert "Inside" in result.output
        assert "Outside" not in result.output

    def test_period_is_selectable(self, tmp_path):
        """@AC-report-8."""
        cfg, store_path = self._config(tmp_path)
        self._seed(store_path, [("Recent", 3), ("Older", 20)])

        narrow = CliRunner().invoke(cli, ["report", "--config", cfg, "--since", "7d"])
        wide = CliRunner().invoke(cli, ["report", "--config", cfg, "--since", "30d"])

        assert "Older" not in narrow.output
        assert "Older" in wide.output

    def test_output_is_markdown_on_stdout(self, tmp_path):
        """ADR-0012: stdout is the default sink."""
        cfg, store_path = self._config(tmp_path)
        self._seed(store_path, [("Alpha", 2)])

        result = CliRunner().invoke(cli, ["report", "--config", cfg])

        assert result.exit_code == 0
        assert result.output.startswith("# Daily Scout report:")
        assert "](https://example.com/alpha)" in result.output, (
            "source link missing (C12)"
        )

    def test_empty_period_exits_zero_with_an_explanation(self, tmp_path):
        """@AC-report-5, @AC-report-6 — an empty period is an answer."""
        cfg, _ = self._config(tmp_path)

        result = CliRunner().invoke(cli, ["report", "--config", cfg])

        assert result.exit_code == 0
        assert "Nothing was delivered in this period." in result.output

    def test_nothing_is_delivered(self, tmp_path):
        """@AC-report-7 — running a report must not post into a channel."""
        cfg, store_path = self._config(tmp_path)
        self._seed(store_path, [("Alpha", 2)])

        with patch("src.dailyscout.plugins.create_delivery") as create_delivery:
            result = CliRunner().invoke(cli, ["report", "--config", cfg])

        assert result.exit_code == 0
        create_delivery.assert_not_called()

    def test_no_source_is_contacted(self, tmp_path):
        """@AC-report-2."""
        cfg, store_path = self._config(tmp_path)
        self._seed(store_path, [("Alpha", 2)])

        with patch("socket.socket") as sock:
            result = CliRunner().invoke(cli, ["report", "--config", cfg])

        assert result.exit_code == 0
        sock.assert_not_called()

    def test_unreadable_store_fails_naming_it(self, tmp_path):
        """An unreadable store must not be mistaken for a quiet period."""
        blocker = tmp_path / "blocker"
        blocker.write_text("a file where a directory must be")
        cfg = tmp_path / "config.json"
        cfg.write_text(json.dumps({"store_path": str(blocker / "articles.db")}))

        result = CliRunner().invoke(cli, ["report", "--config", str(cfg)])

        assert result.exit_code != 0
        assert str(blocker) in result.output
        assert "Nothing was delivered" not in result.output

    def test_unparseable_period_explains_the_forms(self, tmp_path):
        cfg, _ = self._config(tmp_path)

        result = CliRunner().invoke(cli, ["report", "--config", cfg, "--since", "ages"])

        assert result.exit_code != 0
        assert "7d" in result.output

    def test_retention_truncation_is_stated(self, tmp_path):
        """@AC-report-9 — a clamped window must not read as a quiet sector."""
        cfg, store_path = self._config(tmp_path, retention_days=90)
        self._seed(store_path, [("Recent", 2)])

        result = CliRunner().invoke(cli, ["report", "--config", cfg, "--since", "6m"])

        assert result.exit_code == 0
        assert "Earlier history was not retained" in result.output


class TestReportFailsCleanly:
    """report ends in a one-line error, never a traceback (#190)."""

    def test_malformed_json_is_reported_clearly(self, tmp_path):
        path = tmp_path / "config.json"
        path.write_text("{not json")

        result = CliRunner().invoke(cli, ["report", "--config", str(path)])

        assert result.exit_code == 1
        assert "not valid JSON" in result.output
        assert result.exception is None or isinstance(result.exception, SystemExit)

    def test_an_unknown_store_is_reported_clearly(self, tmp_path):
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"store": "postgres"}))

        result = CliRunner().invoke(cli, ["report", "--config", str(path)])

        assert result.exit_code == 1
        assert "postgres" in result.output
        assert result.exception is None or isinstance(result.exception, SystemExit)


class TestValidateAlias:
    """#67 asked for `dailyscout validate`; `check` shipped. Both now work."""

    def test_validate_behaves_like_check(self, tmp_path):
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"batch_size": 0}))

        checked = CliRunner().invoke(cli, ["check", "--config", str(path)])
        validated = CliRunner().invoke(cli, ["validate", "--config", str(path)])

        assert checked.exit_code == validated.exit_code == 1
        assert checked.output == validated.output

    def test_validate_accepts_a_good_config(self, tmp_path):
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"top_n_stories": 3}))

        result = CliRunner().invoke(cli, ["validate", "--config", str(path)])

        assert result.exit_code == 0
        assert "valid" in result.output


class TestInitThenUse:
    """The documented quickstart: `init` writes a config the other commands read."""

    def test_check_reads_the_config_init_wrote(self):
        runner = CliRunner()
        with runner.isolated_filesystem():
            assert runner.invoke(cli, ["init"]).exit_code == 0
            with open("config.json") as handle:
                config = json.load(handle)
            config["batch_size"] = 0  # make it invalid, so being read is observable
            with open("config.json", "w") as handle:
                json.dump(config, handle)

            result = runner.invoke(cli, ["check"])

        assert result.exit_code == 1, "check ignored the config.json that init wrote"
        assert "batch_size" in result.output


class TestCheckResolvesEverySource:
    """TASK-029, @AC-sources-6: each listed source name must be registered."""

    def _check(self, tmp_path, config):
        path = tmp_path / "config.json"
        path.write_text(json.dumps(config))
        return CliRunner().invoke(cli, ["check", "--config", str(path)])

    def test_a_list_of_registered_sources_is_valid(self, tmp_path):
        result = self._check(tmp_path, {"source": ["rss", "hackernews"]})
        assert result.exit_code == 0, result.output

    def test_each_unknown_source_is_named_by_index(self, tmp_path):
        result = self._check(tmp_path, {"source": ["rss", "reddit", "lobsters"]})
        assert result.exit_code == 1
        assert "source[1]: Unknown source adapter 'reddit'" in result.output
        assert "source[2]: Unknown source adapter 'lobsters'" in result.output

    def test_a_single_unknown_source_reads_as_before(self, tmp_path):
        result = self._check(tmp_path, {"source": "reddit"})
        assert "source: Unknown source adapter 'reddit'" in result.output

    def test_a_malformed_list_is_reported_once_not_also_resolved(self, tmp_path):
        result = self._check(tmp_path, {"source": ["rss", "rss"]})
        assert result.exit_code == 1
        assert "1 problem(s)" in result.output


class TestCheckReportsProfileProblems:
    """@AC-context-6 through the CLI: reported before anything is fetched or scored."""

    def test_check_names_the_profile_field(self, tmp_path):
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"profile": {"watch": "Revolut, Klarna"}}))

        result = CliRunner().invoke(cli, ["check", "--config", str(path)])

        assert result.exit_code == 1
        assert "profile.watch" in result.output

    def test_run_refuses_a_malformed_profile_before_fetching(self, tmp_path):
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"profile": {"intrests": ["x"]}}))

        with patch("src.dailyscout.pipeline.create_source") as create_source:
            result = CliRunner().invoke(cli, ["run", "--config", str(path)])

        assert result.exit_code == 1
        assert isinstance(result.exception, SystemExit), (
            f"run raised {type(result.exception).__name__} instead of exiting cleanly"
        )
        assert "Traceback" not in result.output
        create_source.assert_not_called()


class TestCheckShowsProfile:
    def test_legacy_config_shows_deprecation_and_mapping(self, tmp_path):
        path = tmp_path / "config.json"
        path.write_text(
            json.dumps({"user_context": {"industry": "fintech", "focus": "a, b"}})
        )

        result = CliRunner().invoke(cli, ["check", "--config", str(path)])

        assert result.exit_code == 0
        assert "deprecated" in result.output
        assert "Reader profile: interests, sector." in result.output

    def test_no_profile_says_general_interest(self, tmp_path):
        path = tmp_path / "config.json"
        path.write_text(json.dumps({}))

        result = CliRunner().invoke(cli, ["check", "--config", str(path)])

        assert "judged for general interest" in result.output


class TestMistypedConfigPath:
    """Every command that reads a config refuses a named file that is missing (#188)."""

    COMMANDS = [["check"], ["validate"], ["report"], ["run", "--dry-run"]]

    def test_a_mistyped_config_option_fails_and_names_the_file(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.chdir(tmp_path)
        for command in self.COMMANDS:
            result = CliRunner().invoke(cli, [*command, "--config", "confg.json"])
            assert result.exit_code == 1, command
            if command[0] != "run":  # run reports through the logger
                assert "confg.json" in result.output and "no such file" in result.output

    def test_a_mistyped_environment_variable_fails_too(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("DAILYSCOUT_CONFIG", "gone.json")
        result = CliRunner().invoke(cli, ["check"])
        assert result.exit_code == 1
        assert "gone.json" in result.output

    def test_check_with_no_config_anywhere_still_passes(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        monkeypatch.delenv("DAILYSCOUT_CONFIG", raising=False)
        result = CliRunner().invoke(cli, ["check"])
        assert result.exit_code == 0, result.output

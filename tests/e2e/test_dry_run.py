# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""E2E tests for dry-run pipeline mode.

These tests exercise the full pipeline path (config loading → source fetch →
LLM filtering → stdout output) while mocking only external I/O boundaries:
feedparser network calls and the Anthropic SDK.
"""

import json
import time
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli

pytestmark = pytest.mark.e2e


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class _FeedEntry:
    """Dict-like object mimicking a feedparser entry (supports .get() and attribute access)."""

    def __init__(self, title, link, summary="Article summary."):
        self.title = title
        self.link = link
        self.summary = summary
        # Use current time so articles are always within hours_back window
        now = datetime.now(timezone.utc)
        self.published = now.strftime("%a, %d %b %Y %H:%M:%S GMT")
        self.published_parsed = now.timetuple()

    def get(self, key, default=None):
        return getattr(self, key, default)


def _mock_feedparser_parse(url):
    """Return a mock feedparser result with two entries."""
    return SimpleNamespace(
        entries=[
            _FeedEntry(
                "AI Startup Raises $100M",
                f"{url}/ai-startup",
                "An AI startup announced a major funding round.",
            ),
            _FeedEntry(
                "Cloud Costs Decline 20%",
                f"{url}/cloud-costs",
                "Major cloud providers cut prices across regions.",
            ),
        ]
    )


def _make_filter_tool_response(article_count):
    """Build a mock Anthropic response with score_articles tool use."""
    results = [
        {
            "article_number": i + 1,
            "score": 8 - i,
            "category": "Tech" if i % 2 == 0 else "Business",
            "reasoning": f"Relevant article #{i + 1}",
        }
        for i in range(article_count)
    ]
    tool_block = SimpleNamespace(
        type="tool_use",
        name="score_articles",
        input={"results": results},
    )
    response = MagicMock()
    response.content = [tool_block]
    return response


def _test_config(tmp_path):
    """Write a minimal config file and return its path."""
    config = {
        "llm_provider": "claude",
        "top_n_stories": 5,
        "hours_back": 48,
        "min_relevance_score": 3,
        "batch_size": 10,
        "entries_per_feed": 5,
        "batch_sleep_seconds": 0,
    }
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    return str(path)


def _feed_sources(tmp_path):
    """Write a minimal feed sources file and return its path."""
    sources = {
        "US/NORAM": [
            {"name": "TestFeed", "url": "https://test.example.com/rss", "description": "Test"}
        ]
    }
    path = tmp_path / "feeds.json"
    path.write_text(json.dumps(sources))
    return str(path)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestDryRunPipeline:
    def test_dry_run_with_articles(self, tmp_path, capsys, monkeypatch):
        """Full pipeline in dry-run: fetch → filter → print. Mocks only external I/O."""
        config_path = _test_config(tmp_path)
        feed_path = _feed_sources(tmp_path)

        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

        with (
            patch("src.dailyscout.sources.rss.load_feed_sources") as mock_feeds,
            patch("src.dailyscout.sources.rss._parse_feed", side_effect=_mock_feedparser_parse),
            patch("src.dailyscout.llm.claude.Anthropic") as mock_anthropic_cls,
        ):
            mock_feeds.return_value = json.loads((tmp_path / "feeds.json").read_text())
            mock_client = MagicMock()
            mock_client.messages.create.return_value = _make_filter_tool_response(2)
            mock_anthropic_cls.return_value = mock_client

            from src.dailyscout.pipeline import main

            result = main(config_path=config_path, dry_run=True)

        assert result == 0
        captured = capsys.readouterr()
        assert "[dry-run]" in captured.out
        assert "AI Startup Raises $100M" in captured.out

    def test_dry_run_no_articles(self, tmp_path, monkeypatch):
        """Pipeline returns 1 when source returns no articles."""
        config_path = _test_config(tmp_path)

        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

        with (
            patch("src.dailyscout.sources.rss.load_feed_sources") as mock_feeds,
            patch("src.dailyscout.sources.rss._parse_feed") as mock_parse,
            patch("src.dailyscout.llm.claude.Anthropic") as mock_anthropic_cls,
        ):
            mock_feeds.return_value = {"US/NORAM": [{"name": "Empty", "url": "https://empty.test", "description": ""}]}
            mock_parse.return_value = SimpleNamespace(entries=[])
            mock_anthropic_cls.return_value = MagicMock()

            from src.dailyscout.pipeline import main

            result = main(config_path=config_path, dry_run=True)

        assert result == 1

    def test_dry_run_all_filtered(self, tmp_path, capsys, monkeypatch):
        """Pipeline returns 1 when LLM filters out all articles."""
        config_path = _test_config(tmp_path)
        feed_path = _feed_sources(tmp_path)

        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

        # Return empty results so no articles pass filtering
        empty_response = MagicMock()
        tool_block = SimpleNamespace(
            type="tool_use",
            name="score_articles",
            input={"results": []},
        )
        empty_response.content = [tool_block]

        with (
            patch("src.dailyscout.sources.rss.load_feed_sources") as mock_feeds,
            patch("src.dailyscout.sources.rss._parse_feed", side_effect=_mock_feedparser_parse),
            patch("src.dailyscout.llm.claude.Anthropic") as mock_anthropic_cls,
        ):
            mock_feeds.return_value = json.loads((tmp_path / "feeds.json").read_text())
            mock_client = MagicMock()
            mock_client.messages.create.return_value = empty_response
            mock_anthropic_cls.return_value = mock_client

            from src.dailyscout.pipeline import main

            result = main(config_path=config_path, dry_run=True)

        assert result == 1


class TestDryRunViaCLI:
    def test_cli_dry_run_exits_0(self, tmp_path, monkeypatch):
        """Click CLI invocation of --dry-run returns exit code 0."""
        config_path = _test_config(tmp_path)
        feed_path = _feed_sources(tmp_path)

        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

        with (
            patch("src.dailyscout.sources.rss.load_feed_sources") as mock_feeds,
            patch("src.dailyscout.sources.rss._parse_feed", side_effect=_mock_feedparser_parse),
            patch("src.dailyscout.llm.claude.Anthropic") as mock_anthropic_cls,
        ):
            mock_feeds.return_value = json.loads((tmp_path / "feeds.json").read_text())
            mock_client = MagicMock()
            mock_client.messages.create.return_value = _make_filter_tool_response(2)
            mock_anthropic_cls.return_value = mock_client

            runner = CliRunner()
            result = runner.invoke(cli, ["run", "--dry-run", "--config", config_path])

        assert result.exit_code == 0
        assert "[dry-run]" in result.output

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""E2E tests for the full pipeline with a stub delivery adapter.

These tests exercise the entire fetch → filter → summarize → deliver path
(the non-dry-run branch) while mocking only external I/O boundaries:
feedparser network calls, the Anthropic SDK, and the concrete delivery
adapter (replaced with a recording stub so no webhook is actually hit).

Complements tests/e2e/test_dry_run.py which covers the dry-run branch.
"""

import json
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.delivery.base import DeliveryAdapter
from src.dailyscout.models import NewsArticle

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


def _make_summarize_tool_response(article_count):
    """Build a mock Anthropic response with summarize_articles tool use."""
    summaries = [
        {
            "article_number": i + 1,
            "summary": f"Generated summary for article #{i + 1}.",
        }
        for i in range(article_count)
    ]
    tool_block = SimpleNamespace(
        type="tool_use",
        name="summarize_articles",
        input={"summaries": summaries},
    )
    response = MagicMock()
    response.content = [tool_block]
    return response


def _test_config(tmp_path):
    """Write a minimal config file and return its path."""
    config = {
        "llm_provider": "claude",
        "delivery_platform": "slack",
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


def _feed_sources_dict():
    """Return a minimal feed sources dict (inlined — no file needed)."""
    return {
        "US/NORAM": [
            {
                "name": "TestFeed",
                "url": "https://test.example.com/rss",
                "description": "Test",
            }
        ]
    }


class RecordingDeliveryAdapter(DeliveryAdapter):
    """Stub delivery adapter that records format_message and deliver calls.

    Used in E2E tests to verify the pipeline's interaction with the delivery
    interface without hitting a real webhook.
    """

    def __init__(self) -> None:
        self.formatted_articles: list[list[NewsArticle]] = []
        self.delivered_messages: list[Any] = []
        self.deliver_return_value: bool = True

    def format_message(self, articles: list[NewsArticle]) -> dict[str, Any]:
        self.formatted_articles.append(list(articles))
        return {"stub": "message", "article_count": len(articles)}

    def deliver(self, message: Any) -> bool:
        self.delivered_messages.append(message)
        return self.deliver_return_value


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestFullPipelineWithStubDelivery:
    def test_full_pipeline_delivers_articles(self, tmp_path, monkeypatch):
        """Happy path: articles fetched, filtered, summarized, and delivered."""
        config_path = _test_config(tmp_path)
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
        monkeypatch.setenv("SLACK_WEBHOOK_URL", "https://hooks.slack.com/test")

        stub_delivery = RecordingDeliveryAdapter()

        with (
            patch("src.dailyscout.sources.rss.load_feed_sources") as mock_feeds,
            patch("src.dailyscout.sources.rss._parse_feed", side_effect=_mock_feedparser_parse),
            patch("src.dailyscout.llm.claude.Anthropic") as mock_anthropic_cls,
            patch(
                "src.dailyscout.pipeline.create_delivery",
                return_value=stub_delivery,
            ),
        ):
            mock_feeds.return_value = _feed_sources_dict()
            mock_client = MagicMock()
            # Filter call first, then summarize call.
            mock_client.messages.create.side_effect = [
                _make_filter_tool_response(2),
                _make_summarize_tool_response(2),
            ]
            mock_anthropic_cls.return_value = mock_client

            from src.dailyscout.pipeline import main

            result = main(config_path=config_path, dry_run=False)

        assert result == 0
        assert len(stub_delivery.formatted_articles) == 1, (
            "format_message should be called exactly once"
        )
        assert len(stub_delivery.delivered_messages) == 1, (
            "deliver should be called exactly once"
        )
        # Verify the articles passed to format_message carry the generated summaries
        formatted = stub_delivery.formatted_articles[0]
        assert len(formatted) == 2
        assert all(a.summary.startswith("Generated summary") for a in formatted)

    def test_full_pipeline_no_articles_skips_delivery(self, tmp_path, monkeypatch):
        """Empty feed → pipeline exits 1 and delivery is never called."""
        config_path = _test_config(tmp_path)
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
        monkeypatch.setenv("SLACK_WEBHOOK_URL", "https://hooks.slack.com/test")

        stub_delivery = RecordingDeliveryAdapter()

        with (
            patch("src.dailyscout.sources.rss.load_feed_sources") as mock_feeds,
            patch("src.dailyscout.sources.rss._parse_feed") as mock_parse,
            patch("src.dailyscout.llm.claude.Anthropic") as mock_anthropic_cls,
            patch(
                "src.dailyscout.pipeline.create_delivery",
                return_value=stub_delivery,
            ),
        ):
            mock_feeds.return_value = _feed_sources_dict()
            mock_parse.return_value = SimpleNamespace(entries=[])
            mock_anthropic_cls.return_value = MagicMock()

            from src.dailyscout.pipeline import main

            result = main(config_path=config_path, dry_run=False)

        assert result == 1
        assert stub_delivery.formatted_articles == []
        assert stub_delivery.delivered_messages == []

    def test_full_pipeline_all_filtered_skips_delivery(self, tmp_path, monkeypatch):
        """LLM filters out every article → pipeline exits 1, delivery never called."""
        config_path = _test_config(tmp_path)
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
        monkeypatch.setenv("SLACK_WEBHOOK_URL", "https://hooks.slack.com/test")

        stub_delivery = RecordingDeliveryAdapter()

        # Filter returns empty results → no articles survive
        empty_filter_response = MagicMock()
        tool_block = SimpleNamespace(
            type="tool_use",
            name="score_articles",
            input={"results": []},
        )
        empty_filter_response.content = [tool_block]

        with (
            patch("src.dailyscout.sources.rss.load_feed_sources") as mock_feeds,
            patch("src.dailyscout.sources.rss._parse_feed", side_effect=_mock_feedparser_parse),
            patch("src.dailyscout.llm.claude.Anthropic") as mock_anthropic_cls,
            patch(
                "src.dailyscout.pipeline.create_delivery",
                return_value=stub_delivery,
            ),
        ):
            mock_feeds.return_value = _feed_sources_dict()
            mock_client = MagicMock()
            mock_client.messages.create.return_value = empty_filter_response
            mock_anthropic_cls.return_value = mock_client

            from src.dailyscout.pipeline import main

            result = main(config_path=config_path, dry_run=False)

        assert result == 1
        assert stub_delivery.formatted_articles == []
        assert stub_delivery.delivered_messages == []

    def test_full_pipeline_returns_1_when_deliver_fails(self, tmp_path, monkeypatch):
        """If the delivery adapter reports failure, pipeline returns exit 1."""
        config_path = _test_config(tmp_path)
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
        monkeypatch.setenv("SLACK_WEBHOOK_URL", "https://hooks.slack.com/test")

        stub_delivery = RecordingDeliveryAdapter()
        stub_delivery.deliver_return_value = False  # Simulate webhook failure

        with (
            patch("src.dailyscout.sources.rss.load_feed_sources") as mock_feeds,
            patch("src.dailyscout.sources.rss._parse_feed", side_effect=_mock_feedparser_parse),
            patch("src.dailyscout.llm.claude.Anthropic") as mock_anthropic_cls,
            patch(
                "src.dailyscout.pipeline.create_delivery",
                return_value=stub_delivery,
            ),
        ):
            mock_feeds.return_value = _feed_sources_dict()
            mock_client = MagicMock()
            mock_client.messages.create.side_effect = [
                _make_filter_tool_response(2),
                _make_summarize_tool_response(2),
            ]
            mock_anthropic_cls.return_value = mock_client

            from src.dailyscout.pipeline import main

            result = main(config_path=config_path, dry_run=False)

        assert result == 1
        # format_message was called, deliver was called, but deliver returned False
        assert len(stub_delivery.formatted_articles) == 1
        assert len(stub_delivery.delivered_messages) == 1

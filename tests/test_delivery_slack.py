# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Unit tests for SlackAdapter."""

from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.delivery.slack import SlackAdapter
from src.dailyscout.models import NewsArticle


def _make_article(title: str, category: str = "Tech", score: int = 7) -> NewsArticle:
    return NewsArticle(
        title=title,
        link=f"https://example.com/{title.lower().replace(' ', '-')}",
        description=f"Description of {title}",
        published="2026-03-08",
        summary=f"Summary of {title}",
        source="TestSource",
        category=category,
        region="US/NORAM",
        relevance_score=score,
    )


@pytest.fixture()
def adapter() -> SlackAdapter:
    return SlackAdapter(webhook_url="https://hooks.slack.com/test")


class TestFormatMessage:
    def test_groups_by_category(self, adapter: SlackAdapter) -> None:
        articles = [
            _make_article("Tech Story", category="Tech"),
            _make_article("Biz Story", category="Business"),
        ]
        payload = adapter.format_message(articles)
        text = str(payload)
        assert "TECH NEWS" in text
        assert "BUSINESS NEWS" in text

    def test_empty_articles(self, adapter: SlackAdapter) -> None:
        payload = adapter.format_message([])
        assert "blocks" in payload
        assert isinstance(payload["blocks"], list)


class TestDeliver:
    def test_deliver_success(self, adapter: SlackAdapter) -> None:
        mock_response = MagicMock()
        mock_response.status_code = 200
        with patch("requests.post", return_value=mock_response):
            result = adapter.deliver({"blocks": []})
        assert result is True

    def test_deliver_failure_on_exception(self, adapter: SlackAdapter) -> None:
        with patch("requests.post", side_effect=Exception("network error")):
            result = adapter.deliver({"blocks": []})
        assert result is False

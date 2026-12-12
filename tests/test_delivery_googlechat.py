# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Unit tests for GoogleChatAdapter."""

from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.delivery.googlechat import GoogleChatAdapter
from src.dailyscout.models import NewsArticle


def _make_article(title: str, category: str = "Tech", score: int = 7) -> NewsArticle:
    return NewsArticle(
        title=title,
        link=f"https://example.com/{title.lower().replace(' ', '-')}",
        description=f"Description of {title}",
        published="2026-03-09",
        summary=f"Summary of {title}",
        source="TestSource",
        category=category,
        region="US/NORAM",
        relevance_score=score,
    )


@pytest.fixture()
def adapter() -> GoogleChatAdapter:
    return GoogleChatAdapter(webhook_url="https://chat.googleapis.com/test")


class TestFormatMessage:
    def test_groups_by_category(self, adapter: GoogleChatAdapter) -> None:
        articles = [
            _make_article("Tech Story", category="Tech"),
            _make_article("Biz Story", category="Business"),
        ]
        payload = adapter.format_message(articles)
        assert "TECH NEWS" in payload["text"]
        assert "BUSINESS NEWS" in payload["text"]

    def test_payload_has_text_key(self, adapter: GoogleChatAdapter) -> None:
        articles = [_make_article("Tech Story")]
        payload = adapter.format_message(articles)
        assert "text" in payload
        assert isinstance(payload["text"], str)

    def test_unexpected_category_is_rendered_under_other(
        self, adapter: GoogleChatAdapter
    ) -> None:
        # An off-schema category, or none, used to drop the article from the
        # body while it was still delivered and recorded.
        articles = [
            _make_article("Tech Story", category="Tech"),
            _make_article("Science Story", category="Science"),
            _make_article("Unlabelled Story", category=None),  # type: ignore[arg-type]
        ]
        text = adapter.format_message(articles)["text"]
        assert "OTHER NEWS" in text
        assert "Science Story" in text
        assert "Unlabelled Story" in text

    def test_no_other_section_when_every_category_is_known(
        self, adapter: GoogleChatAdapter
    ) -> None:
        payload = adapter.format_message([_make_article("Tech Story")])
        assert "OTHER NEWS" not in payload["text"]

    def test_empty_articles(self, adapter: GoogleChatAdapter) -> None:
        payload = adapter.format_message([])
        assert "text" in payload
        assert "Daily Scout digest — " in payload["text"]


class TestDeliver:
    def test_deliver_success(self, adapter: GoogleChatAdapter) -> None:
        mock_response = MagicMock()
        mock_response.status_code = 200
        with patch("requests.post", return_value=mock_response):
            result = adapter.deliver({"text": "hello"})
        assert result is True

    def test_deliver_failure_on_exception(self, adapter: GoogleChatAdapter) -> None:
        with patch("requests.post", side_effect=Exception("network error")):
            result = adapter.deliver({"text": "hello"})
        assert result is False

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

    def test_unexpected_category_is_rendered_under_other(
        self, adapter: SlackAdapter
    ) -> None:
        # An off-schema category, or none, used to drop the article from the
        # body while it was still delivered and recorded.
        articles = [
            _make_article("Tech Story", category="Tech"),
            _make_article("Science Story", category="Science"),
            _make_article("Unlabelled Story", category=None),  # type: ignore[arg-type]
        ]
        text = str(adapter.format_message(articles))
        assert "OTHER NEWS" in text
        assert "Science Story" in text
        assert "Unlabelled Story" in text

    def test_no_other_section_when_every_category_is_known(
        self, adapter: SlackAdapter
    ) -> None:
        payload = adapter.format_message([_make_article("Tech Story")])
        assert "OTHER NEWS" not in str(payload)

    def test_footer_does_not_name_a_model_provider(
        self, adapter: SlackAdapter
    ) -> None:
        # The adapter cannot know which provider wrote the digest, so the
        # footer must not claim one.
        footer = adapter.format_message([_make_article("Tech Story")])["blocks"][-1]
        text = footer["elements"][0]["text"]
        assert "Daily Scout" in text
        for provider in ("Claude", "OpenAI", "GPT", "Gemini", "LiteLLM"):
            assert provider not in text

    def test_footer_says_daily_scout_reported_the_digest(
        self, adapter: SlackAdapter
    ) -> None:
        """@AC-wording-3."""
        articles = [_make_article("Story 1"), _make_article("Story 2")]
        for article in articles:
            article.region = "EMEA"
        footer = adapter.format_message(articles)["blocks"][-1]
        assert (
            footer["elements"][0]["text"]
            == "Reported by Daily Scout • 2 stories from 1 region"
        )

    @pytest.mark.parametrize(
        "regions, expected",
        [
            ([], "0 stories from 0 regions"),
            (["EMEA"], "1 story from 1 region"),
            (["EMEA", "EMEA"], "2 stories from 1 region"),
            (["EMEA", "APAC"], "2 stories from 2 regions"),
        ],
    )
    def test_footer_counts_are_pluralised(
        self, adapter: SlackAdapter, regions: list[str], expected: str
    ) -> None:
        articles = [_make_article(f"Story {i}") for i in range(len(regions))]
        for article, region in zip(articles, regions):
            article.region = region
        footer = adapter.format_message(articles)["blocks"][-1]
        assert footer["elements"][0]["text"].endswith(expected)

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

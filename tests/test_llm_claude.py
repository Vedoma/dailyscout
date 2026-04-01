# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for src/dailyscout/llm/claude.py."""

import sys
from importlib import reload
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.models import NewsArticle


# Helpers

def _make_article(**kwargs) -> NewsArticle:
    defaults = dict(
        title="Test Article",
        link="https://example.com",
        description="A test description",
        published="2024-01-01",
        source="TestFeed",
        region="EMEA",
    )
    return NewsArticle(**{**defaults, **kwargs})


def _make_tool_use_block(name: str, input_data: dict) -> SimpleNamespace:
    """Build a mock Anthropic tool_use content block."""
    return SimpleNamespace(type="tool_use", name=name, input=input_data)


def _make_response(*blocks) -> MagicMock:
    """Build a mock Anthropic Messages response."""
    response = MagicMock()
    response.content = list(blocks)
    return response


@pytest.fixture()
def adapter():
    """ClaudeAdapter with a mocked _client; anthropic is already installed."""
    mock_anthropic = MagicMock()
    with patch.dict(sys.modules, {"anthropic": mock_anthropic}):
        import src.dailyscout.llm.claude as mod
        reload(mod)
        a = mod.ClaudeAdapter(api_key="test-key")
    a._client = MagicMock()
    return a


# filter_and_categorize

class TestFilterAndCategorize:
    _config = {
        "batch_size": 5,
        "min_relevance_score": 5,
        "top_n_stories": 10,
        "retry_max_attempts": 1,
        "model": "claude-sonnet-4-20250514",
    }

    def test_happy_path_scores_and_filters(self, adapter):
        articles = [_make_article(title=f"Article {i}") for i in range(3)]

        block = _make_tool_use_block("score_articles", {"results": [
            {"article_number": 1, "score": 8, "category": "Tech", "reasoning": "r1"},
            {"article_number": 2, "score": 3, "category": "Skip", "reasoning": "r2"},
            {"article_number": 3, "score": 7, "category": "Business", "reasoning": "r3"},
        ]})
        adapter._client.messages.create.return_value = _make_response(block)

        result = adapter.filter_and_categorize(articles, self._config)

        assert len(result) == 2
        assert result[0].relevance_score == 8
        assert result[0].category == "Tech"
        assert result[1].relevance_score == 7
        assert result[1].category == "Business"

    def test_skips_batch_when_no_tool_use_block(self, adapter):
        articles = [_make_article()]
        adapter._client.messages.create.return_value = _make_response()

        result = adapter.filter_and_categorize(articles, self._config)
        assert result == []

    def test_skips_batch_on_api_error(self, adapter):
        articles = [_make_article()]
        adapter._client.messages.create.side_effect = RuntimeError("API error")

        result = adapter.filter_and_categorize(articles, self._config)
        assert result == []

    def test_respects_top_n(self, adapter):
        articles = [_make_article(title=f"A{i}") for i in range(5)]
        config = {**self._config, "top_n_stories": 2}

        block = _make_tool_use_block("score_articles", {"results": [
            {"article_number": i + 1, "score": 6, "category": "Tech", "reasoning": "r"}
            for i in range(5)
        ]})
        adapter._client.messages.create.return_value = _make_response(block)

        result = adapter.filter_and_categorize(articles, config)
        assert len(result) == 2

    def test_results_sorted_by_score_descending(self, adapter):
        articles = [_make_article(title=f"A{i}") for i in range(3)]
        config = {**self._config, "min_relevance_score": 1}

        block = _make_tool_use_block("score_articles", {"results": [
            {"article_number": 1, "score": 5, "category": "Tech", "reasoning": "r"},
            {"article_number": 2, "score": 9, "category": "Tech", "reasoning": "r"},
            {"article_number": 3, "score": 7, "category": "Tech", "reasoning": "r"},
        ]})
        adapter._client.messages.create.return_value = _make_response(block)

        result = adapter.filter_and_categorize(articles, config)
        scores = [a.relevance_score for a in result]
        assert scores == sorted(scores, reverse=True)


# generate_summaries

class TestGenerateSummaries:
    _config = {"retry_max_attempts": 1, "model": "claude-sonnet-4-20250514"}

    def test_happy_path_sets_summaries(self, adapter):
        articles = [_make_article(title="A1"), _make_article(title="A2")]

        block = _make_tool_use_block("summarize_articles", {"summaries": [
            {"article_number": 1, "summary": "Summary one."},
            {"article_number": 2, "summary": "Summary two."},
        ]})
        adapter._client.messages.create.return_value = _make_response(block)

        result = adapter.generate_summaries(articles, self._config)
        assert result[0].summary == "Summary one."
        assert result[1].summary == "Summary two."

    def test_falls_back_to_description_when_no_tool_use_block(self, adapter):
        article = _make_article(description="Fallback text")
        adapter._client.messages.create.return_value = _make_response()

        result = adapter.generate_summaries([article], self._config)
        assert result[0].summary.startswith("Fallback text")

    def test_falls_back_to_description_on_api_error(self, adapter):
        article = _make_article(description="Fallback on error")
        adapter._client.messages.create.side_effect = RuntimeError("fail")

        result = adapter.generate_summaries([article], self._config)
        assert result[0].summary.startswith("Fallback on error")

    def test_all_articles_guaranteed_summary(self, adapter):
        """Every article must have a non-empty summary even with partial API results."""
        articles = [_make_article(title=f"A{i}", description=f"Desc {i}") for i in range(3)]

        block = _make_tool_use_block("summarize_articles", {"summaries": [
            {"article_number": 1, "summary": "Only this one."},
        ]})
        adapter._client.messages.create.return_value = _make_response(block)

        result = adapter.generate_summaries(articles, self._config)
        assert all(a.summary for a in result)


# model resolution

class TestModelResolution:
    _base_config = {"batch_size": 1, "min_relevance_score": 1, "top_n_stories": 10, "retry_max_attempts": 1}

    def _score_block(self):
        return _make_tool_use_block("score_articles", {"results": [
            {"article_number": 1, "score": 8, "category": "Tech", "reasoning": "r"},
        ]})

    def _summary_block(self):
        return _make_tool_use_block("summarize_articles", {"summaries": [
            {"article_number": 1, "summary": "S."},
        ]})

    def test_filter_uses_model_filter_key(self, adapter):
        adapter._client.messages.create.return_value = _make_response(self._score_block())
        config = {**self._base_config, "model_filter": "claude-haiku-4-5-20251001", "model": "claude-sonnet-4-20250514"}
        adapter.filter_and_categorize([_make_article()], config)
        call_kwargs = adapter._client.messages.create.call_args[1]
        assert call_kwargs["model"] == "claude-haiku-4-5-20251001"

    def test_filter_falls_back_to_model_key(self, adapter):
        adapter._client.messages.create.return_value = _make_response(self._score_block())
        config = {**self._base_config, "model": "claude-sonnet-4-20250514"}
        adapter.filter_and_categorize([_make_article()], config)
        call_kwargs = adapter._client.messages.create.call_args[1]
        assert call_kwargs["model"] == "claude-sonnet-4-20250514"

    def test_summarize_uses_model_summarize_key(self, adapter):
        adapter._client.messages.create.return_value = _make_response(self._summary_block())
        config = {**self._base_config, "model_summarize": "claude-sonnet-4-20250514", "model": "claude-haiku-4-5-20251001"}
        adapter.generate_summaries([_make_article()], config)
        call_kwargs = adapter._client.messages.create.call_args[1]
        assert call_kwargs["model"] == "claude-sonnet-4-20250514"

    def test_summarize_falls_back_to_model_key(self, adapter):
        adapter._client.messages.create.return_value = _make_response(self._summary_block())
        config = {**self._base_config, "model": "claude-sonnet-4-20250514"}
        adapter.generate_summaries([_make_article()], config)
        call_kwargs = adapter._client.messages.create.call_args[1]
        assert call_kwargs["model"] == "claude-sonnet-4-20250514"


# batch_sleep_seconds
class TestBatchSleep:
    _base_config = {"batch_size": 5, "min_relevance_score": 1, "top_n_stories": 10, "retry_max_attempts": 1}

    def _score_block(self):
        return _make_tool_use_block("score_articles", {"results": [
            {"article_number": 1, "score": 8, "category": "Tech", "reasoning": "r"},
        ]})

    def test_default_sleep_is_one_second(self, adapter):
        adapter._client.messages.create.return_value = _make_response(self._score_block())
        with patch("src.dailyscout.llm.claude.time.sleep") as mock_sleep:
            adapter.filter_and_categorize([_make_article()], self._base_config)
        mock_sleep.assert_called_once_with(1.0)

    def test_custom_sleep_is_respected(self, adapter):
        adapter._client.messages.create.return_value = _make_response(self._score_block())
        config = {**self._base_config, "batch_sleep_seconds": 0.0}
        with patch("src.dailyscout.llm.claude.time.sleep") as mock_sleep:
            adapter.filter_and_categorize([_make_article()], config)
        mock_sleep.assert_called_once_with(0.0)

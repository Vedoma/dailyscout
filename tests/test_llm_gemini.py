# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for src/dailyscout/llm/gemini.py."""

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


def _make_function_call(name: str, args_dict: dict) -> SimpleNamespace:
    """Build a mock Gemini function_call object."""
    return SimpleNamespace(function_call=SimpleNamespace(name=name, args=args_dict))


def _make_response(*parts) -> MagicMock:
    """Build a mock Gemini GenerateContentResponse."""
    content = SimpleNamespace(parts=list(parts))
    candidate = SimpleNamespace(content=content)
    response = MagicMock()
    response.candidates = [candidate]
    return response


def _make_no_fc_part() -> SimpleNamespace:
    """A response part with no function_call (falsy)."""
    return SimpleNamespace(function_call=None)


@pytest.fixture()
def adapter():
    """GeminiAdapter with mocked google-genai; does not require google-genai installed."""
    mock_genai = MagicMock()
    mock_types = MagicMock()

    # Make types.Tool / FunctionDeclaration / Schema / etc. return plain mocks
    mock_types.Tool.return_value = MagicMock()
    mock_types.FunctionDeclaration.return_value = MagicMock()
    mock_types.Schema.return_value = MagicMock()
    mock_types.GenerateContentConfig.return_value = MagicMock()
    mock_types.ToolConfig.return_value = MagicMock()
    mock_types.FunctionCallingConfig.return_value = MagicMock()

    mock_google = MagicMock()
    mock_google.genai = mock_genai

    with patch.dict(
        sys.modules,
        {
            "google": mock_google,
            "google.genai": mock_genai,
            "google.genai.types": mock_types,
        },
    ):
        import src.dailyscout.llm.gemini as mod
        reload(mod)
        a = mod.GeminiAdapter(api_key="test-key")

    # Replace client with a plain MagicMock we control
    a._client = MagicMock()
    a._types = mock_types
    return a


# ImportError when google-genai is absent

def test_import_error_when_google_genai_missing():
    """GeminiAdapter raises ImportError with install hint if google-genai is not installed."""
    with patch.dict(sys.modules, {"google": None, "google.genai": None}):
        import src.dailyscout.llm.gemini as mod
        reload(mod)
        with pytest.raises(ImportError, match=r'pip install "dailyscout\[gemini\]"'):
            mod.GeminiAdapter(api_key="test")


# filter_and_categorize


class TestFilterAndCategorize:
    _config = {
        "batch_size": 5,
        "min_relevance_score": 5,
        "top_n_stories": 10,
        "retry_max_attempts": 1,
        "model": "gemini-2.0-flash",
    }

    def test_happy_path_scores_and_filters(self, adapter):
        articles = [_make_article(title=f"Article {i}") for i in range(3)]

        part = _make_function_call("score_articles", {"results": [
            {"article_number": 1, "score": 8, "category": "Tech", "reasoning": "r1"},
            {"article_number": 2, "score": 3, "category": "Skip", "reasoning": "r2"},
            {"article_number": 3, "score": 7, "category": "Business", "reasoning": "r3"},
        ]})
        adapter._client.models.generate_content.return_value = _make_response(part)

        result = adapter.filter_and_categorize(articles, self._config)

        assert len(result) == 2
        assert result[0].relevance_score == 8
        assert result[0].category == "Tech"
        assert result[1].relevance_score == 7
        assert result[1].category == "Business"

    def test_skips_batch_when_no_function_call(self, adapter):
        articles = [_make_article()]
        adapter._client.models.generate_content.return_value = _make_response(
            _make_no_fc_part()
        )

        result = adapter.filter_and_categorize(articles, self._config)
        assert result == []

    def test_skips_batch_on_api_error(self, adapter):
        articles = [_make_article()]
        adapter._client.models.generate_content.side_effect = RuntimeError("API error")

        result = adapter.filter_and_categorize(articles, self._config)
        assert result == []

    def test_respects_top_n(self, adapter):
        articles = [_make_article(title=f"A{i}") for i in range(5)]
        config = {**self._config, "top_n_stories": 2}

        part = _make_function_call("score_articles", {"results": [
            {"article_number": i + 1, "score": 6, "category": "Tech", "reasoning": "r"}
            for i in range(5)
        ]})
        adapter._client.models.generate_content.return_value = _make_response(part)

        result = adapter.filter_and_categorize(articles, config)
        assert len(result) == 2

    def test_results_sorted_by_score_descending(self, adapter):
        articles = [_make_article(title=f"A{i}") for i in range(3)]
        config = {**self._config, "min_relevance_score": 1}

        part = _make_function_call("score_articles", {"results": [
            {"article_number": 1, "score": 5, "category": "Tech", "reasoning": "r"},
            {"article_number": 2, "score": 9, "category": "Tech", "reasoning": "r"},
            {"article_number": 3, "score": 7, "category": "Tech", "reasoning": "r"},
        ]})
        adapter._client.models.generate_content.return_value = _make_response(part)

        result = adapter.filter_and_categorize(articles, config)
        scores = [a.relevance_score for a in result]
        assert scores == sorted(scores, reverse=True)


# generate_summaries


class TestGenerateSummaries:
    _config = {"retry_max_attempts": 1, "model": "gemini-2.0-flash"}

    def test_happy_path_sets_summaries(self, adapter):
        articles = [_make_article(title="A1"), _make_article(title="A2")]

        part = _make_function_call("summarize_articles", {"summaries": [
            {"article_number": 1, "summary": "Summary one."},
            {"article_number": 2, "summary": "Summary two."},
        ]})
        adapter._client.models.generate_content.return_value = _make_response(part)

        result = adapter.generate_summaries(articles, self._config)
        assert result[0].summary == "Summary one."
        assert result[1].summary == "Summary two."

    def test_falls_back_to_description_when_no_function_call(self, adapter):
        article = _make_article(description="Fallback text")
        adapter._client.models.generate_content.return_value = _make_response(
            _make_no_fc_part()
        )

        result = adapter.generate_summaries([article], self._config)
        assert result[0].summary.startswith("Fallback text")

    def test_falls_back_to_description_on_api_error(self, adapter):
        article = _make_article(description="Fallback on error")
        adapter._client.models.generate_content.side_effect = RuntimeError("fail")

        result = adapter.generate_summaries([article], self._config)
        assert result[0].summary.startswith("Fallback on error")

    def test_all_articles_guaranteed_summary(self, adapter):
        """Every article must have a non-empty summary even with partial API results."""
        articles = [_make_article(title=f"A{i}", description=f"Desc {i}") for i in range(3)]

        part = _make_function_call("summarize_articles", {"summaries": [
            {"article_number": 1, "summary": "Only this one."},
        ]})
        adapter._client.models.generate_content.return_value = _make_response(part)

        result = adapter.generate_summaries(articles, self._config)
        assert all(a.summary for a in result)


# model resolution

class TestModelResolution:
    _base_config = {"batch_size": 1, "min_relevance_score": 1, "top_n_stories": 10, "retry_max_attempts": 1}

    def _score_part(self):
        return _make_function_call("score_articles", {"results": [
            {"article_number": 1, "score": 8, "category": "Tech", "reasoning": "r"},
        ]})

    def _summary_part(self):
        return _make_function_call("summarize_articles", {"summaries": [
            {"article_number": 1, "summary": "S."},
        ]})

    def test_filter_uses_model_filter_key(self, adapter):
        adapter._client.models.generate_content.return_value = _make_response(self._score_part())
        config = {**self._base_config, "model_filter": "gemini-2.0-flash-lite", "model": "gemini-2.0-flash"}
        adapter.filter_and_categorize([_make_article()], config)
        call_kwargs = adapter._client.models.generate_content.call_args[1]
        assert call_kwargs["model"] == "gemini-2.0-flash-lite"

    def test_filter_falls_back_to_model_key(self, adapter):
        adapter._client.models.generate_content.return_value = _make_response(self._score_part())
        config = {**self._base_config, "model": "gemini-2.0-flash"}
        adapter.filter_and_categorize([_make_article()], config)
        call_kwargs = adapter._client.models.generate_content.call_args[1]
        assert call_kwargs["model"] == "gemini-2.0-flash"

    def test_summarize_uses_model_summarize_key(self, adapter):
        adapter._client.models.generate_content.return_value = _make_response(self._summary_part())
        config = {**self._base_config, "model_summarize": "gemini-2.0-flash", "model": "gemini-2.0-flash-lite"}
        adapter.generate_summaries([_make_article()], config)
        call_kwargs = adapter._client.models.generate_content.call_args[1]
        assert call_kwargs["model"] == "gemini-2.0-flash"

    def test_summarize_falls_back_to_model_key(self, adapter):
        adapter._client.models.generate_content.return_value = _make_response(self._summary_part())
        config = {**self._base_config, "model": "gemini-2.0-flash"}
        adapter.generate_summaries([_make_article()], config)
        call_kwargs = adapter._client.models.generate_content.call_args[1]
        assert call_kwargs["model"] == "gemini-2.0-flash"


# batch_sleep_seconds
class TestBatchSleep:
    _base_config = {"batch_size": 5, "min_relevance_score": 1, "top_n_stories": 10, "retry_max_attempts": 1}

    def _score_part(self):
        return _make_function_call("score_articles", {"results": [
            {"article_number": 1, "score": 8, "category": "Tech", "reasoning": "r"},
        ]})

    def test_default_sleep_is_one_second(self, adapter):
        adapter._client.models.generate_content.return_value = _make_response(self._score_part())
        with patch("src.dailyscout.llm.gemini.time.sleep") as mock_sleep:
            adapter.filter_and_categorize([_make_article()], self._base_config)
        mock_sleep.assert_called_once_with(1.0)

    def test_custom_sleep_is_respected(self, adapter):
        adapter._client.models.generate_content.return_value = _make_response(self._score_part())
        config = {**self._base_config, "batch_sleep_seconds": 0.0}
        with patch("src.dailyscout.llm.gemini.time.sleep") as mock_sleep:
            adapter.filter_and_categorize([_make_article()], config)
        mock_sleep.assert_called_once_with(0.0)


# ---------------------------------------------------------------------------
# Request timeout (NFR-001): the SDK's default is no timeout at all.
# ---------------------------------------------------------------------------


def test_client_is_built_with_the_request_timeout():
    mock_genai, mock_types = MagicMock(), MagicMock()
    mock_genai.types = mock_types  # `from google.genai import types` reads the attribute
    mock_google = MagicMock()
    mock_google.genai = mock_genai
    with patch.dict(
        sys.modules,
        {"google": mock_google, "google.genai": mock_genai, "google.genai.types": mock_types},
    ):
        import src.dailyscout.llm.gemini as mod

        reload(mod)
        mod.GeminiAdapter(api_key="test-key")

    # HttpOptions takes milliseconds.
    mock_types.HttpOptions.assert_called_once_with(timeout=mod.REQUEST_TIMEOUT_SECONDS * 1000)
    assert mock_genai.Client.call_args.kwargs["http_options"] is mock_types.HttpOptions.return_value


def test_the_real_sdk_receives_the_timeout_in_seconds():
    """Guards the unit: the SDK must end up with 600 s, not 600 ms or 600 000 s."""
    pytest.importorskip("google.genai")
    from google.genai._api_client import get_timeout_in_seconds

    import src.dailyscout.llm.gemini as mod

    reload(mod)
    client = mod.GeminiAdapter(api_key="test-key")._client
    seconds = get_timeout_in_seconds(client._api_client._http_options.timeout)
    assert seconds == mod.REQUEST_TIMEOUT_SECONDS == 600

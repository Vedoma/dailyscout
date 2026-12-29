# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for src/dailyscout/llm/litellm.py."""

import json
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


def _make_tool_call(name: str, arguments: dict) -> SimpleNamespace:
    fn = SimpleNamespace(name=name, arguments=json.dumps(arguments))
    return SimpleNamespace(function=fn)


def _make_response(*tool_calls) -> MagicMock:
    message = SimpleNamespace(tool_calls=list(tool_calls))
    choice = SimpleNamespace(message=message)
    response = MagicMock()
    response.choices = [choice]
    return response


@pytest.fixture()
def adapter():
    """LiteLLMAdapter with mocked litellm module; does not require litellm installed."""
    mock_litellm_module = MagicMock()
    with patch.dict(sys.modules, {"litellm": mock_litellm_module}):
        import src.dailyscout.llm.litellm as mod
        reload(mod)
        a = mod.LiteLLMAdapter()
    # _litellm is the module reference stored on the adapter
    a._litellm = MagicMock()
    return a


# ImportError when litellm package is absent
def test_import_error_when_litellm_missing():
    """LiteLLMAdapter raises ImportError with install hint if litellm is not installed."""
    with patch.dict(sys.modules, {"litellm": None}):
        import src.dailyscout.llm.litellm as mod
        reload(mod)
        with pytest.raises(ImportError, match=r'pip install "dailyscout\[litellm\]"'):
            mod.LiteLLMAdapter()


# filter_and_categorize

class TestFilterAndCategorize:
    _config = {
        "batch_size": 5,
        "min_relevance_score": 5,
        "top_n_stories": 10,
        "retry_max_attempts": 1,
        "model": "openai/responses/gpt-6.2-sol",
    }

    def test_happy_path_scores_and_filters(self, adapter):
        articles = [_make_article(title=f"Article {i}") for i in range(3)]

        tool_call = _make_tool_call("score_articles", {"results": [
            {"article_number": 1, "score": 8, "category": "Tech", "reasoning": "r1"},
            {"article_number": 2, "score": 3, "category": "Skip", "reasoning": "r2"},
            {"article_number": 3, "score": 7, "category": "Business", "reasoning": "r3"},
        ]})
        adapter._litellm.completion.return_value = _make_response(tool_call)

        result = adapter.filter_and_categorize(articles, self._config)

        assert len(result) == 2
        assert result[0].relevance_score == 8
        assert result[0].category == "Tech"
        assert result[1].relevance_score == 7
        assert result[1].category == "Business"

    def test_skips_batch_when_no_tool_call(self, adapter):
        articles = [_make_article()]
        adapter._litellm.completion.return_value = _make_response()

        result = adapter.filter_and_categorize(articles, self._config)
        assert result == []

    def test_skips_batch_on_api_error(self, adapter):
        articles = [_make_article()]
        adapter._litellm.completion.side_effect = RuntimeError("API error")

        result = adapter.filter_and_categorize(articles, self._config)
        assert result == []

    def test_respects_top_n(self, adapter):
        articles = [_make_article(title=f"A{i}") for i in range(5)]
        config = {**self._config, "top_n_stories": 2}

        tool_call = _make_tool_call("score_articles", {"results": [
            {"article_number": i + 1, "score": 6, "category": "Tech", "reasoning": "r"}
            for i in range(5)
        ]})
        adapter._litellm.completion.return_value = _make_response(tool_call)

        result = adapter.filter_and_categorize(articles, config)
        assert len(result) == 2

    def test_results_sorted_by_score_descending(self, adapter):
        articles = [_make_article(title=f"A{i}") for i in range(3)]
        config = {**self._config, "min_relevance_score": 1}

        tool_call = _make_tool_call("score_articles", {"results": [
            {"article_number": 1, "score": 5, "category": "Tech", "reasoning": "r"},
            {"article_number": 2, "score": 9, "category": "Tech", "reasoning": "r"},
            {"article_number": 3, "score": 7, "category": "Tech", "reasoning": "r"},
        ]})
        adapter._litellm.completion.return_value = _make_response(tool_call)

        result = adapter.filter_and_categorize(articles, config)
        scores = [a.relevance_score for a in result]
        assert scores == sorted(scores, reverse=True)


# generate_summaries

class TestGenerateSummaries:
    _config = {"retry_max_attempts": 1, "model": "openai/responses/gpt-6.2-sol"}

    def test_happy_path_sets_summaries(self, adapter):
        articles = [_make_article(title="A1"), _make_article(title="A2")]

        tool_call = _make_tool_call("summarize_articles", {"summaries": [
            {"article_number": 1, "summary": "Summary one."},
            {"article_number": 2, "summary": "Summary two."},
        ]})
        adapter._litellm.completion.return_value = _make_response(tool_call)

        result = adapter.generate_summaries(articles, self._config)
        assert result[0].summary == "Summary one."
        assert result[1].summary == "Summary two."

    def test_falls_back_to_description_when_no_tool_call(self, adapter):
        article = _make_article(description="Fallback text")
        adapter._litellm.completion.return_value = _make_response()

        result = adapter.generate_summaries([article], self._config)
        assert result[0].summary.startswith("Fallback text")

    def test_falls_back_to_description_on_api_error(self, adapter):
        article = _make_article(description="Fallback on error")
        adapter._litellm.completion.side_effect = RuntimeError("fail")

        result = adapter.generate_summaries([article], self._config)
        assert result[0].summary.startswith("Fallback on error")

    def test_all_articles_guaranteed_summary(self, adapter):
        """Every article must have a non-empty summary even with partial API results."""
        articles = [_make_article(title=f"A{i}", description=f"Desc {i}") for i in range(3)]

        tool_call = _make_tool_call("summarize_articles", {"summaries": [
            {"article_number": 1, "summary": "Only this one."},
        ]})
        adapter._litellm.completion.return_value = _make_response(tool_call)

        result = adapter.generate_summaries(articles, self._config)
        assert all(a.summary for a in result)


# model resolution

class TestModelResolution:
    _base_config = {"batch_size": 1, "min_relevance_score": 1, "top_n_stories": 10, "retry_max_attempts": 1}

    def _score_tool_call(self):
        return _make_tool_call("score_articles", {"results": [
            {"article_number": 1, "score": 8, "category": "Tech", "reasoning": "r"},
        ]})

    def _summary_tool_call(self):
        return _make_tool_call("summarize_articles", {"summaries": [
            {"article_number": 1, "summary": "S."},
        ]})

    def test_filter_uses_model_filter_key(self, adapter):
        adapter._litellm.completion.return_value = _make_response(self._score_tool_call())
        config = {**self._base_config, "model_filter": "ollama/llama3.2", "model": "openai/responses/gpt-6.2-sol"}
        adapter.filter_and_categorize([_make_article()], config)
        call_kwargs = adapter._litellm.completion.call_args[1]
        assert call_kwargs["model"] == "ollama/llama3.2"

    def test_filter_falls_back_to_model_key(self, adapter):
        adapter._litellm.completion.return_value = _make_response(self._score_tool_call())
        config = {**self._base_config, "model": "openai/responses/gpt-6.2-sol"}
        adapter.filter_and_categorize([_make_article()], config)
        call_kwargs = adapter._litellm.completion.call_args[1]
        assert call_kwargs["model"] == "openai/responses/gpt-6.2-sol"

    def test_summarize_uses_model_summarize_key(self, adapter):
        adapter._litellm.completion.return_value = _make_response(self._summary_tool_call())
        config = {**self._base_config, "model_summarize": "ollama/mistral", "model": "openai/responses/gpt-6-luna"}
        adapter.generate_summaries([_make_article()], config)
        call_kwargs = adapter._litellm.completion.call_args[1]
        assert call_kwargs["model"] == "ollama/mistral"

    def test_summarize_falls_back_to_model_key(self, adapter):
        adapter._litellm.completion.return_value = _make_response(self._summary_tool_call())
        config = {**self._base_config, "model": "openai/responses/gpt-6.2-sol"}
        adapter.generate_summaries([_make_article()], config)
        call_kwargs = adapter._litellm.completion.call_args[1]
        assert call_kwargs["model"] == "openai/responses/gpt-6.2-sol"


# batch_sleep_seconds
class TestBatchSleep:
    _base_config = {"batch_size": 5, "min_relevance_score": 1, "top_n_stories": 10, "retry_max_attempts": 1}

    def _score_tool_call(self):
        return _make_tool_call("score_articles", {"results": [
            {"article_number": 1, "score": 8, "category": "Tech", "reasoning": "r"},
        ]})

    def test_default_sleep_is_one_second(self, adapter):
        adapter._litellm.completion.return_value = _make_response(self._score_tool_call())
        with patch("src.dailyscout.llm.litellm.time.sleep") as mock_sleep:
            adapter.filter_and_categorize([_make_article()], self._base_config)
        mock_sleep.assert_called_once_with(1.0)

    def test_custom_sleep_is_respected(self, adapter):
        adapter._litellm.completion.return_value = _make_response(self._score_tool_call())
        config = {**self._base_config, "batch_sleep_seconds": 0.0}
        with patch("src.dailyscout.llm.litellm.time.sleep") as mock_sleep:
            adapter.filter_and_categorize([_make_article()], config)
        mock_sleep.assert_called_once_with(0.0)


class TestNoNetworkOnConstruction:
    """LiteLLM must not phone home when the adapter is built.

    Unpatched, ``import litellm`` downloads a model cost map from
    raw.githubusercontent.com. Asserted in a subprocess: litellm is cached
    after its first import, so an in-process check would pass regardless.
    """

    _PROBE = """
import os, socket, sys
attempts = []
real = socket.socket.connect
def guard(self, address):
    if self.family in (socket.AF_INET, socket.AF_INET6):
        attempts.append(address)
        raise OSError("blocked by test")
    return real(self, address)
socket.socket.connect = guard
{setup}
from dailyscout.llm.litellm import LiteLLMAdapter
adapter = LiteLLMAdapter()
{use}
print(f"{{len(attempts)}}|{{os.environ.get('LITELLM_LOCAL_MODEL_COST_MAP')}}")
"""

    def _run(self, setup: str = "", use: str = "") -> tuple[int, str]:
        import pathlib
        import subprocess
        import sys

        result = subprocess.run(
            [sys.executable, "-c", self._PROBE.format(setup=setup, use=use)],
            capture_output=True,
            text=True,
            cwd=pathlib.Path(__file__).resolve().parents[1],
        )
        assert result.returncode == 0, result.stderr
        attempts, value = result.stdout.strip().splitlines()[-1].split("|")
        return int(attempts), value

    def test_constructing_the_adapter_makes_no_network_call(self) -> None:
        attempts, _ = self._run()
        assert attempts == 0, "LiteLLMAdapter reached the network on construction"

    def test_a_claude_model_contacts_only_its_provider(self) -> None:
        """#618: its first call also fetched a header list from GitHub."""
        attempts, _ = self._run(
            setup="os.environ.update(ANTHROPIC_API_KEY='k', "
            "ANTHROPIC_API_BASE='http://192.0.2.1')",
            use="""
try:
    adapter._litellm.completion(
        model='anthropic/claude-sonnet-5-6', max_retries=0,
        messages=[{'role': 'user', 'content': 'hi'}],
    )
except Exception:
    pass
assert attempts, 'the provider was never called'
attempts[:] = [a for a in attempts if a[0] != '192.0.2.1']
""",
        )
        assert attempts == 0, "LiteLLM contacted someone other than the provider"

    def test_a_users_own_setting_is_respected(self) -> None:
        _, value = self._run(setup="os.environ['LITELLM_LOCAL_MODEL_COST_MAP'] = 'False'")
        assert value == "False", "the adapter overrode an explicit user choice"


class TestLiteLLMLogsStayOutOfTheOutput:
    """LiteLLM's per-call INFO logs reach neither stdout nor the run log (#454).

    Asserted in a subprocess: logger levels are process-wide, and LiteLLM's
    handler picks stdout or stderr per record when it emits.
    """

    _PROBE = """
import logging, os
{setup}
logging.basicConfig(level=logging.INFO)
from dailyscout.llm.litellm import LiteLLMAdapter
LiteLLMAdapter()
logging.getLogger("LiteLLM").info("per-call chatter")
logging.getLogger("LiteLLM").warning("a real warning")
"""

    def _run(self, setup: str = "") -> tuple[str, str]:
        import pathlib
        import subprocess
        import sys

        result = subprocess.run(
            [sys.executable, "-c", self._PROBE.format(setup=setup)],
            capture_output=True,
            text=True,
            cwd=pathlib.Path(__file__).resolve().parents[1],
        )
        assert result.returncode == 0, result.stderr
        return result.stdout, result.stderr

    def test_info_is_dropped_and_warnings_still_show(self) -> None:
        out, err = self._run()
        assert "per-call chatter" not in out + err
        assert "a real warning" in out + err

    def test_a_users_own_litellm_log_is_respected(self) -> None:
        out, err = self._run(setup="os.environ['LITELLM_LOG'] = 'INFO'")
        assert "per-call chatter" in out + err

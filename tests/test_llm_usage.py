# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""A run reports the model calls and tokens it used, and its duration (ADR-0020).

@AC-usage-1 … @AC-usage-4.
"""

import logging
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.llm.base import LLMAdapter, ModelUsage
from src.dailyscout.models import NewsArticle


class _Fake(LLMAdapter):
    """Scores and summarises everything; records usage when *records*."""

    def __init__(self, records: bool = True, survivors: bool = True) -> None:
        self.records = records
        self.survivors = survivors

    def filter_and_categorize(self, articles, config):
        if self.records:
            self._record_usage("scorer", 100, 10)
            self._record_usage("scorer", 50, 5)
        return list(articles) if self.survivors else []

    def generate_summaries(self, articles, config):
        if self.records:
            self._record_usage("writer", 2000, 300)
        for a in articles:
            a.summary = "s"
        return articles


def _article() -> NewsArticle:
    return NewsArticle(
        title="T",
        link="https://a.test/1",
        description="d",
        published="2026-01-01",
        source="S",
        region="Global",
    )


class TestRecording:
    def test_nothing_recorded_is_none(self):
        assert _Fake(records=False).usage() is None

    def test_calls_and_tokens_sum_per_model(self):
        llm = _Fake()
        llm.filter_and_categorize([], {})
        llm.generate_summaries([], {})
        assert llm.usage() == {
            "scorer": ModelUsage(calls=2, input_tokens=150, output_tokens=15),
            "writer": ModelUsage(calls=1, input_tokens=2000, output_tokens=300),
        }

    @pytest.mark.parametrize("missing", [None, "12", True, MagicMock()])
    def test_a_missing_count_is_missing_not_zero(self, missing):
        llm = _Fake()
        llm._record_usage("m", missing, 5)
        assert llm.usage() == {"m": ModelUsage(calls=1, calls_without_counts=1)}


class TestSdkFields:
    """Each built-in reads its own SDK's token fields."""

    @pytest.mark.parametrize(
        "module, cls, response",
        [
            (
                "claude",
                "ClaudeAdapter",
                SimpleNamespace(usage=SimpleNamespace(input_tokens=7, output_tokens=3)),
            ),
            (
                "openai",
                "OpenAIAdapter",
                SimpleNamespace(usage=SimpleNamespace(input_tokens=7, output_tokens=3)),
            ),
            (
                "litellm",
                "LiteLLMAdapter",
                SimpleNamespace(
                    usage=SimpleNamespace(prompt_tokens=7, completion_tokens=3)
                ),
            ),
            (
                "gemini",
                "GeminiAdapter",
                SimpleNamespace(
                    usage_metadata=SimpleNamespace(
                        prompt_token_count=7,
                        candidates_token_count=1,
                        thoughts_token_count=2,  # billed as output too
                    )
                ),
            ),
        ],
    )
    def test_counts_come_from_the_response(self, module, cls, response):
        import importlib

        mod = importlib.import_module(f"src.dailyscout.llm.{module}")
        adapter = object.__new__(getattr(mod, cls))  # no client needed
        adapter._record_response_usage("m", response)
        adapter._record_response_usage("m", SimpleNamespace())
        assert adapter.usage() == {
            "m": ModelUsage(
                calls=2, input_tokens=7, output_tokens=3, calls_without_counts=1
            )
        }


def _main(llm, dry_run=False, articles=None):
    delivery = MagicMock()
    delivery.deliver.return_value = True
    with (
        patch("src.dailyscout.pipeline.load_config", return_value={}),
        patch("src.dailyscout.pipeline.create_source") as source,
        patch("src.dailyscout.pipeline.create_llm", return_value=llm),
        patch("src.dailyscout.pipeline.create_delivery", return_value=delivery),
        patch("src.dailyscout.pipeline.create_store") as store,
    ):
        source.return_value.fetch.return_value = (
            [_article()] if articles is None else articles
        )
        store.return_value.has_delivered.return_value = False
        from src.dailyscout.pipeline import main

        return main(dry_run=dry_run)


class TestRunLog:
    def test_a_delivered_run_reports_usage_per_model(self, caplog):
        """@AC-usage-1."""
        with caplog.at_level(logging.INFO):
            assert _main(_Fake()) == 0
        assert (
            "LLM usage: scorer — 2 call(s), 150 input / 15 output tokens" in caplog.text
        )
        assert (
            "LLM usage: writer — 1 call(s), 2,000 input / 300 output tokens"
            in caplog.text
        )

    def test_a_dry_run_reports_what_scoring_used(self, caplog):
        """@AC-usage-2."""
        with caplog.at_level(logging.INFO):
            assert _main(_Fake(), dry_run=True) == 0
        assert "LLM usage: scorer — 2 call(s)" in caplog.text
        assert "writer" not in caplog.text

    def test_nothing_surviving_still_reports(self, caplog):
        with caplog.at_level(logging.INFO):
            assert _main(_Fake(survivors=False)) == 1
        assert "LLM usage: scorer" in caplog.text

    def test_an_adapter_that_records_nothing_still_runs(self, caplog):
        """@AC-usage-3."""
        with caplog.at_level(logging.INFO):
            assert _main(_Fake(records=False)) == 0
        assert "LLM usage: not reported by this provider" in caplog.text

    @pytest.mark.parametrize(
        "llm, articles, code",
        [(_Fake(), None, 0), (_Fake(), [], 1), (_Fake(survivors=False), None, 1)],
    )
    def test_every_exit_reports_its_duration(self, caplog, llm, articles, code):
        """@AC-usage-4."""
        with caplog.at_level(logging.INFO):
            assert _main(llm, articles=articles) == code
        assert "Run finished in " in caplog.text

    def test_no_usage_line_when_the_model_was_never_called(self, caplog):
        with caplog.at_level(logging.INFO):
            _main(_Fake(), articles=[])
        assert "LLM usage" not in caplog.text

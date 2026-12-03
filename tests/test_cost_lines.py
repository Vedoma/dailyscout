# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Each command states its cost (TASK-064, ADR-0026; @AC-cost-1, @AC-cost-2)."""

import logging
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.cost import cost_lines, cost_of, money
from src.dailyscout.llm.base import ModelUsage
from src.dailyscout.models import NewsArticle

PRICES = {
    "prices": {
        "currency": "EUR",
        "models": {"small": {"input": 0.25, "output": 1.25}, "big": {"input": 3, "output": 15}},
    }
}


def _usage(**models: tuple[int, int]) -> dict[str, ModelUsage]:
    return {
        name: ModelUsage(calls=1, input_tokens=i, output_tokens=o)
        for name, (i, o) in models.items()
    }


class TestCostOf:
    def test_tokens_are_priced_per_million(self) -> None:
        cost = cost_of(_usage(big=(1_000_000, 100_000)), PRICES)

        assert cost.per_model == {"big": pytest.approx(4.5)}
        assert cost.total == pytest.approx(4.5)
        assert cost.currency == "EUR"

    def test_an_unpriced_model_is_named_not_zero(self) -> None:
        """@AC-cost-2."""
        cost = cost_of(_usage(small=(2_000_000, 0), other=(10**9, 10**9)), PRICES)

        assert cost.unpriced == ["other"]
        assert "other" not in cost.per_model
        assert cost.total == pytest.approx(0.5)

    def test_it_is_pure(self) -> None:
        usage = _usage(big=(123, 456))
        assert cost_of(usage, PRICES) == cost_of(usage, PRICES)


class TestLines:
    def test_one_line_per_model_and_a_total(self) -> None:
        """@AC-cost-1."""
        lines = cost_lines(_usage(small=(1_000_000, 0), big=(0, 100_000)), PRICES)

        assert lines == [
            "LLM cost: small — 0.2500 EUR",
            "LLM cost: big — 1.5000 EUR",
            "Total cost: 1.7500 EUR",
        ]

    def test_the_total_says_what_it_leaves_out(self) -> None:
        """@AC-cost-2."""
        lines = cost_lines(_usage(small=(1_000_000, 0), mystery=(5, 5)), PRICES)

        assert "LLM cost: mystery — no price configured" in lines
        assert lines[-1] == "Total cost: 0.2500 EUR (leaves out unpriced: mystery)"

    def test_nothing_priced_states_no_total(self) -> None:
        lines = cost_lines(_usage(mystery=(5, 5)), PRICES)

        assert lines[-1] == "Total cost: not stated, because no model used has a price"

    def test_without_prices_one_line_says_so(self) -> None:
        assert cost_lines(_usage(big=(1, 1)), {}) == [
            "LLM cost: not stated, because no prices are configured"
        ]

    def test_no_usage_no_lines(self) -> None:
        assert cost_lines({}, PRICES) == []

    def test_money_format(self) -> None:
        assert money(0.04123, "USD") == "0.0412 USD"


class TestCommands:
    """@AC-cost-1: run, kb build and kb ask log the same lines."""

    def test_a_run_logs_its_cost(self, tmp_path, caplog) -> None:
        article = NewsArticle(
            title="T", link="https://ex.com/1", description="", published="",
            source="S", region="", relevance_score=8, category="Tech",
        )
        llm = MagicMock()
        llm.filter_and_categorize.side_effect = lambda arts, cfg: arts
        llm.generate_summaries.side_effect = lambda arts, cfg: arts
        llm.usage.return_value = _usage(big=(1_000_000, 0))
        delivery = MagicMock()
        delivery.deliver.return_value = True
        source = MagicMock()
        source.fetch.return_value = [article]
        config = {"store_path": str(tmp_path / "s.db"), **PRICES}
        caplog.set_level(logging.INFO)
        with (
            patch("src.dailyscout.pipeline.load_config", return_value=config),
            patch("src.dailyscout.pipeline.create_source", return_value=source),
            patch("src.dailyscout.pipeline.create_llm", return_value=llm),
            patch("src.dailyscout.pipeline.create_delivery", return_value=delivery),
        ):
            from src.dailyscout.pipeline import main

            assert main() == 0

        assert "LLM usage: big — 1 call(s)" in caplog.text
        assert "LLM cost: big — 3.0000 EUR" in caplog.text
        assert "Total cost: 3.0000 EUR" in caplog.text

    def test_kb_ask_logs_its_cost(self, caplog) -> None:
        from src.dailyscout.pipeline import _log_usage

        llm = MagicMock()
        llm.usage.return_value = _usage(small=(4_000_000, 0))
        caplog.set_level(logging.INFO)

        _log_usage(llm, PRICES)

        assert "Total cost: 1.0000 EUR" in caplog.text

    def test_kb_ask_states_its_cost_end_to_end(self, tmp_path, caplog) -> None:
        from tests.test_kb_ask import FakeLLM, Setup, _article

        setup = Setup(
            tmp_path,
            prices={"models": {"fake-writer": {"input": 10, "output": 100}}},
        )
        setup.deliver(_article(1))
        setup.build()
        caplog.set_level(logging.INFO)

        setup.ask("Acme", FakeLLM())

        # FakeLLM records 300 input and 40 output tokens per answer.
        assert "LLM cost: fake-writer — 0.0070 USD" in caplog.text

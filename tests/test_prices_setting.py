# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The reader's prices (TASK-063, ADR-0026 Prices come from configuration)."""

import json

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.config import _DEFAULT_CONFIG
from src.dailyscout.config_schema import validate
from src.dailyscout.cost import configured_models, currency_of, unpriced_models

GOOD = {"currency": "EUR", "models": {"claude-x": {"input": 3, "output": 15.5}}}


def test_no_price_is_bundled() -> None:
    assert "prices" not in _DEFAULT_CONFIG


def test_a_well_formed_price_table_is_valid() -> None:
    assert validate({"prices": GOOD}) == []
    assert validate({"prices": {}}) == []
    assert validate({"prices": {"models": {"m": {"input": 0, "output": 0}}}}) == []


@pytest.mark.parametrize(
    ("prices", "problem"),
    [
        ({"currency": "euro"}, "prices.currency: expected three letters"),
        ({"currency": "U$D"}, "prices.currency: expected three letters"),
        ({"currency": 840}, "prices.currency: expected three letters"),
        ({"modles": {}}, "prices.modles: unknown field"),
        ({"models": []}, "prices.models: expected an object"),
        ({"models": {"m": 3}}, "prices.models.m: expected an object"),
        ({"models": {"m": {"input": 1}}}, "prices.models.m.output: required but missing"),
        ({"models": {"m": {"input": -1, "output": 1}}}, "prices.models.m.input: must be >= 0"),
        ({"models": {"m": {"input": "3", "output": 1}}}, "prices.models.m.input: expected a number"),
        ({"models": {"m": {"input": True, "output": 1}}}, "prices.models.m.input: expected a number"),
        ({"models": {"m": {"input": 1, "output": 1, "cached": 0.3}}}, "prices.models.m.cached: unknown field"),
        ({"models": {" ": {"input": 1, "output": 1}}}, "prices.models: a model name must not be empty"),
    ],
)
def test_each_problem_is_named(prices, problem) -> None:
    problems = validate({"prices": prices})
    assert any(p.startswith(problem) for p in problems), problems


def test_prices_must_be_an_object() -> None:
    [problem] = validate({"prices": "cheap"})
    assert problem.startswith("prices: expected dict")


class TestModels:
    def test_configured_models_follow_the_fallbacks(self) -> None:
        assert configured_models({"model": "a"}) == ["a"]
        assert configured_models({"model": "a", "model_filter": "b"}) == ["b", "a"]
        assert configured_models({"model_filter": "b", "model_summarize": "b"}) == ["b"]

    def test_unpriced_models(self) -> None:
        config = {"model": "a", "model_filter": "b", "prices": {"models": {"b": {"input": 1, "output": 1}}}}
        assert unpriced_models(config) == ["a"]

    def test_currency_defaults_to_usd(self) -> None:
        assert currency_of({}) == "USD"
        assert currency_of({"prices": {"currency": "PLN"}}) == "PLN"


class TestCheck:
    def _check(self, tmp_path, **config):
        path = tmp_path / "config.json"
        path.write_text(json.dumps(config))
        return CliRunner().invoke(cli, ["check", "--config", str(path)])

    def test_without_prices_it_says_runs_report_tokens(self, tmp_path) -> None:
        result = self._check(tmp_path)

        assert result.exit_code == 0
        assert "No prices: runs report tokens, not cost." in result.output

    def test_an_unpriced_model_is_warned_about(self, tmp_path) -> None:
        result = self._check(
            tmp_path,
            model="big",
            model_filter="small",
            prices={"currency": "EUR", "models": {"small": {"input": 0.25, "output": 1.25}}},
        )

        assert result.exit_code == 0, result.output
        assert "Prices (EUR): 1 model(s) priced." in result.output
        assert "! big has no price in prices.models" in result.output
        assert "! small" not in result.output

    def test_invalid_prices_fail_with_the_others(self, tmp_path) -> None:
        result = self._check(tmp_path, prices={"currency": "x"}, top_n_stories=0)

        assert result.exit_code == 1
        assert "prices.currency" in result.output and "top_n_stories" in result.output

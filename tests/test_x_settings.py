# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The X settings and source prices (TASK-079, ADR-0028; @AC-x-6)."""

import json

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.config_schema import required_credentials, validate

X = {
    "accounts": [{"username": "acme", "id": "1234567890"}],
    "include_replies": False,
    "include_reposts": True,
    "max_posts_per_run": 50,
    "monthly_budget": 20,
}
PRICES = {"prices": {"sources": {"x": {"post_read": 0.005, "user_read": 0.01}}}}


def test_a_complete_configuration_is_valid() -> None:
    assert validate({"x": X, **PRICES}) == []
    assert validate({"x": {"accounts": []}}) == []


@pytest.mark.parametrize(
    ("x", "start"),
    [
        ({"acounts": []}, "x.acounts: unknown field"),
        ({"accounts": "acme"}, "x.accounts: expected list"),
        ({"accounts": ["acme"]}, "x.accounts[0]: expected an object"),
        ({"accounts": [{"username": "acme"}]}, "x.accounts[0].id: expected the account's numeric id"),
        ({"accounts": [{"username": "acme", "id": "@acme"}]}, "x.accounts[0].id: expected the account's numeric id"),
        ({"accounts": [{"username": "", "id": "1"}]}, "x.accounts[0].username: expected a non-empty string"),
        ({"accounts": [{"username": "a", "id": "1", "name": "A"}]}, "x.accounts[0].name: unknown field"),
        ({"include_replies": "no"}, "x.include_replies: expected bool"),
        ({"max_posts_per_run": 0}, "x.max_posts_per_run: must be >= 1"),
        ({"max_posts_per_run": True}, "x.max_posts_per_run: expected int"),
        ({"monthly_budget": -1}, "x.monthly_budget: must be >= 0"),
    ],
)
def test_each_problem_is_named(x, start) -> None:
    problems = validate({"x": x})
    assert any(p.startswith(start) for p in problems), problems


def test_the_id_hint_names_discover() -> None:
    [problem] = validate({"x": {"accounts": [{"username": "acme", "id": "acme"}]}})
    assert "dailyscout discover https://x.com/<handle>" in problem


@pytest.mark.parametrize(
    ("sources", "start"),
    [
        ({"x": 0.005}, "prices.sources.x: expected an object"),
        ({"x": {"post_read": "cheap"}}, "prices.sources.x.post_read: expected a number"),
        ({"x": {"post_read": -0.1}}, "prices.sources.x.post_read: must be >= 0"),
        ([], "prices.sources: expected an object"),
    ],
)
def test_source_prices_are_checked(sources, start) -> None:
    problems = validate({"prices": {"sources": sources}})
    assert any(p.startswith(start) for p in problems), problems


def test_a_budget_without_a_post_price_is_refused() -> None:
    """@AC-x-6."""
    problems = validate({"x": {"monthly_budget": 10}})

    assert any(p.startswith("x.monthly_budget: needs prices.sources.x.post_read") for p in problems)
    assert validate({"x": {"monthly_budget": 10}, **PRICES}) == []


def test_the_token_is_listed_when_x_is_a_source() -> None:
    assert required_credentials({"source": ["rss", "x"]})["source:x"] == ["X_BEARER_TOKEN"]
    assert required_credentials({"source": "x"})["source:x"] == ["X_BEARER_TOKEN"]
    assert "source:x" not in required_credentials({"source": "rss"})


def test_check_reports_the_budget_problem(tmp_path) -> None:
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"x": {"monthly_budget": 5}}))

    result = CliRunner().invoke(cli, ["check", "--config", str(path)])

    assert result.exit_code == 1 and "x.monthly_budget" in result.output


def test_check_lists_the_token_now_x_is_registered(tmp_path) -> None:
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"source": ["rss", "x"], "x": {"monthly_budget": 5}, **PRICES}))

    result = CliRunner().invoke(cli, ["check", "--config", str(path)])

    assert result.exit_code == 0, result.output
    assert "source:x" in result.output and "X_BEARER_TOKEN" in result.output

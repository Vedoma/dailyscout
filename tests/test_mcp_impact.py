# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The MCP server's ``impact`` tool (ADR-0036, TASK-124; @AC-coverage-10)."""

import json
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from src.dailyscout.impact_report import as_data, report_for
from src.dailyscout.models import Coverage, Impact, ImpactCheck, SourceCheck
from src.dailyscout.store.sqlite import SQLiteArticleStore
from tests.test_kb_serve import _article, _call, _fingerprint, _tools

NOW = datetime.now(timezone.utc)
DAY = timedelta(days=1)
CLINIC = {"name": "Clinic app", "about": "SECRET-ABOUT", "depends_on": ["SECRET-DEP"]}


@pytest.fixture()
def config(tmp_path) -> dict:
    """Two impacts on one event, a near miss, and the record of one run."""
    config = {"store_path": str(tmp_path / "articles.db"), "stakes": [CLINIC]}
    store = SQLiteArticleStore(path=config["store_path"])
    store.open({})
    hostile = _article(1, title="Rules\x1b[31m tighten", link="javascript:alert(1)")
    rule = Impact("Clinic app", "direct", "It needs a permit.", [hostile], "A quote.", True)
    [first] = store.record_impacts([rule], [], NOW - 3 * DAY)
    again = Impact("Clinic app", "direct", "x", [_article(2)], "q", True, repeats=first.id)
    unsure = Impact("Clinic app", "possible", "Fees may rise.", [_article(3)])
    aside = ImpactCheck("https://ex.com/4", ["Clinic app"], "aside", "A proposal", _article(4))
    store.record_impacts([again, unsure], [aside], NOW - DAY)
    sources = [SourceCheck("A", True, 4), SourceCheck("B", False)]
    store.record_coverage(Coverage(NOW - DAY, sources, 4, 4, 4, near_misses=1))
    store.close()
    return config


def test_it_returns_the_impacts_and_what_was_checked(config) -> None:
    """@AC-coverage-10"""
    result = _call(config, "impact", {}).structured_content
    [clinic] = result["stakes"]
    assert clinic["stake"] == "Clinic app"
    fees, rule = clinic["impacts"]
    assert (fees["level"], fees["confirmed"], fees["quote"]) == ("possible", False, None)
    assert rule == {
        "date": f"{NOW - 3 * DAY:%Y-%m-%d}",
        "level": "direct",
        "confirmed": True,
        "effect": "It needs a permit.",
        "quote": "A quote.",
        "articles": [{"title": "Rules[31m tighten", "source": "Wire", "link": None}],
        "reported_again": [
            {
                "date": f"{NOW - DAY:%Y-%m-%d}",
                "articles": [
                    {"title": "Story 2", "source": "Wire", "link": "https://ex.com/2"}
                ],
            }
        ],
    }
    assert "4 new articles from 1 of 2 sources, in 1 run" in result["checked"]
    assert "Did not answer: B." in result["checked"]
    assert result["near_misses"] is None


def test_it_says_what_the_command_says(config) -> None:
    for near_misses in (False, True):
        report = report_for(config, 90 * DAY, "clinic APP", near_misses)
        arguments = {"stake": "clinic APP", "near_misses": near_misses}
        assert _call(config, "impact", arguments).structured_content == as_data(report)


def test_near_misses_come_with_their_reason(config) -> None:
    result = _call(config, "impact", {"near_misses": True}).structured_content
    [near] = result["near_misses"]
    assert (near["article"]["title"], near["reason"]) == ("Story 4", "A proposal")
    assert result["stakes"] == []


def test_it_calls_no_model_and_changes_nothing(config, tmp_path) -> None:
    before = _fingerprint(tmp_path)
    with patch("src.dailyscout.kb.ask.create_llm") as create_llm:
        _call(config, "impact", {})
        _call(config, "impact", {"near_misses": True})
    create_llm.assert_not_called()
    assert _fingerprint(tmp_path) == before


def test_of_a_stake_it_returns_the_name_alone(config) -> None:
    """Do not return a stake's `about` or `depends_on`."""
    for arguments in ({}, {"near_misses": True}):
        assert "SECRET" not in json.dumps(_call(config, "impact", arguments).structured_content)


@pytest.mark.parametrize(
    ("arguments", "problem"),
    [
        ({"stake": "Nope"}, "There is no stake 'Nope'. Set or recorded: Clinic app."),
        ({"since_days": 0}, "since_days must be from 1 to 3650."),
    ],
)
def test_a_problem_is_one_line(config, arguments, problem) -> None:
    result = _call(config, "impact", arguments)
    assert result.is_error and problem in result.content[0].text


def test_an_agent_is_told_to_say_what_was_not_checked(config) -> None:
    [tool] = [t for t in _tools(config).tools if t.name == "impact"]
    assert "which sources never answered" in tool.description

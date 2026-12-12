# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The research-paper settings (TASK-092, ADR-0030; @AC-paper-2, @AC-paper-3)."""

import json

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.config_schema import required_credentials, validate

PAPERS = {
    "disciplines": ["ai", "chemistry"],
    "max_per_run": 50,
    "contact_email": "reader@example.org",
}


def test_a_complete_configuration_is_valid() -> None:
    assert validate({"source": ["rss", "papers"], "papers": PAPERS}) == []
    assert validate({"source": "papers", "papers": {"disciplines": ["humanities"]}}) == []


@pytest.mark.parametrize(
    ("papers", "start"),
    [
        ({"disciplines": ["ai"], "max": 5}, "papers.max: unknown field"),
        ({"disciplines": "ai"}, "papers.disciplines: expected list"),
        ({"disciplines": ["ai"], "max_per_run": 0}, "papers.max_per_run: must be >= 1"),
        ({"disciplines": ["ai"], "max_per_run": True}, "papers.max_per_run: expected int"),
        ({"disciplines": ["ai"], "contact_email": "nobody"}, "papers.contact_email: expected an email"),
        ({"disciplines": ["ai"], "contact_email": 1}, "papers.contact_email: expected str"),
        ({"disciplines": ["ai", 3]}, "papers.disciplines[1]: unknown discipline 3"),
    ],
)
def test_each_problem_is_named(papers, start) -> None:
    problems = validate({"papers": papers})
    assert any(p.startswith(start) for p in problems), problems


def test_an_unknown_discipline_is_named_with_the_valid_ones() -> None:
    """@AC-paper-2."""
    [problem] = validate({"source": "papers", "papers": {"disciplines": ["ai", "alchemy"]}})

    assert problem.startswith("papers.disciplines[1]: unknown discipline 'alchemy'")
    assert "Expected one of: ai, computer-science, mathematics" in problem
    assert problem.endswith("humanities, multidisciplinary")


@pytest.mark.parametrize(
    "config",
    [
        {"source": ["rss", "papers"]},
        {"source": "papers", "papers": {}},
        {"source": ["papers"], "papers": {"disciplines": []}},
    ],
)
def test_papers_without_disciplines_are_refused(config) -> None:
    """@AC-paper-3."""
    [problem] = validate(config)

    assert problem.startswith("papers.disciplines: research papers need at least one discipline")
    assert "ai, computer-science" in problem


def test_settings_alone_do_not_need_papers_as_a_source() -> None:
    assert validate({"source": "rss", "papers": {}}) == []


def test_papers_need_no_environment_variable() -> None:
    needed = required_credentials({"source": ["rss", "papers"], "papers": PAPERS})
    assert not any(name.startswith("source:") for name in needed)


@pytest.mark.parametrize(
    ("papers", "expected"),
    [
        ({"disciplines": ["alchemy"]}, "papers.disciplines[0]: unknown discipline 'alchemy'"),
        ({"disciplines": []}, "papers.disciplines: research papers need at least one discipline"),
    ],
)
def test_check_reports_the_discipline_problem(tmp_path, papers, expected) -> None:
    """@AC-paper-2 and @AC-paper-3, through the command the reader runs."""
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"source": ["rss", "papers"], "papers": papers}))

    result = CliRunner().invoke(cli, ["check", "--config", str(path)])

    assert result.exit_code == 1 and expected in result.output

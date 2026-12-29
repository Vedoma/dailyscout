# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Stakes in the knowledge base (ADR-0036, TASK-123; @AC-coverage-8, -9)."""

import logging
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from src.dailyscout.kb.serve import read_page_result
from src.dailyscout.llm._answer import QUESTION_NOTICE
from src.dailyscout.llm._plan import PLAN_SYSTEM, plan_with
from src.dailyscout.llm.base import QuestionPlan
from src.dailyscout.models import Impact, NewsArticle
from src.dailyscout.stakes import named_stakes
from tests.test_kb_ask import FakeLLM, Setup, _article

NOW = datetime.now(timezone.utc)
CLINIC = {
    "name": "Clinic app",
    "about": "Telemedicine <b>for</b> clinics",
    "depends_on": ["Device rules", "Stripe"],
    "changes_if": ["a new duty"],
}
ENDED = {"name": "Old shop", "about": "Sold mugs", "depends_on": ["Kilns"], "until": "2026-01-01"}


def _art(n: int, **over) -> NewsArticle:
    values = {
        "title": f"Report {n}",
        "link": f"https://example.org/{n}",
        "description": "",
        "published": "",
        "source": "Example News",
        "region": "",
    }
    return NewsArticle(**{**values, **over})


def _impact(stake: str, effect: str, *articles, **over) -> Impact:
    values = {"quote": f"Quote for {effect}", "confirmed": True, **over}
    return Impact(stake, "direct", effect, list(articles), **values)


@pytest.fixture()
def setup(tmp_path) -> Setup:
    setup = Setup(tmp_path, kb_min_mentions=1, stakes=[CLINIC, ENDED])
    setup.deliver(*(_article(n) for n in (1, 2)))
    return setup


def _record(setup: Setup, *impacts: Impact, days: int = 1) -> list[Impact]:
    store = setup.store()
    try:
        return store.record_impacts(list(impacts), [], NOW - timedelta(days=days))
    finally:
        store.close()


def _pages(setup: Setup) -> dict[str, str]:
    root = Path(setup.store_path).parent / "knowledge-base"
    return {str(p.relative_to(root)): p.read_text() for p in root.rglob("*.md")}


class TestPages:
    def test_each_stake_with_an_impact_has_a_page(self, setup) -> None:
        """@AC-coverage-8"""
        [first] = _record(setup, _impact("Clinic app", "Rule", _art(1)), days=9)
        _record(setup, _impact("Clinic app", "Fee", _art(2)), days=2)
        _record(setup, _impact("Clinic app", "Rule", _art(3), repeats=first.id))
        _record(setup, _impact("A removed stake", "Gone", _art(4)))
        setup.build()
        pages = _pages(setup)
        assert {p for p in pages if p.startswith("stakes/")} == {
            "stakes/a-removed-stake.md",
            "stakes/clinic-app.md",
        }
        page = pages["stakes/clinic-app.md"]
        assert page.startswith("<!-- Written by `dailyscout kb build`.")
        assert "# Clinic app\n\nAt stake · 2 impacts · [Index](../index.md)\n" in page
        day = f"{NOW - timedelta(days=2):%Y-%m-%d}"
        assert (
            f"- **{day}, Direct impact:** Fee  \n"
            "  “Quote for Fee”\n"
            "    - [Report 2](https://example.org/2) (Example News)\n"
        ) in page
        assert page.index("Fee") < page.index("Rule")
        assert "[Report 3](https://example.org/3) (Example News), reported again on" in page

    def test_the_index_lists_them_first(self, setup) -> None:
        _record(setup, _impact("Clinic app", "Rule", _art(1)))
        setup.build()
        index = _pages(setup)["index.md"]
        assert "## At stake\n\n- [Clinic app](stakes/clinic-app.md) — 1 impact\n" in index
        assert index.index("## At stake") < index.index("## Organisations")

    def test_without_an_impact_there_is_no_page(self, setup) -> None:
        setup.build()
        assert "At stake" not in _pages(setup)["index.md"]
        assert not [p for p in _pages(setup) if p.startswith("stakes/")]

    def test_a_page_shows_only_the_name_of_a_stake(self, setup) -> None:
        _record(setup, _impact("Clinic app", "Rule", _art(1)))
        setup.build()
        text = "".join(_pages(setup).values())
        assert "Telemedicine" not in text and "Device rules" not in text

    def test_hostile_text_stays_text(self, setup) -> None:
        bad = "[x](https://evil.example)\n# Heading <script>"
        article = _art(1, title=bad, link="javascript:alert(1)", source=bad)
        _record(setup, _impact("Clinic app", bad, article, quote=bad))
        setup.build()
        page = _pages(setup)["stakes/clinic-app.md"]
        assert "\n# Heading" not in page and "<script>" not in page
        assert "javascript:" not in page and "\\[x\\]" in page

    def test_an_agent_can_read_the_page(self, setup) -> None:
        _record(setup, _impact("Clinic app", "Rule", _art(1)))
        setup.build()
        page = read_page_result(setup.config, "stakes/clinic-app.md")
        assert page["markdown"] == _pages(setup)["stakes/clinic-app.md"]


class TestNaming:
    CONFIG = {"stakes": [CLINIC, ENDED, {"name": "AI", "about": "x"}]}

    @pytest.mark.parametrize(
        ("question", "names"),
        [
            ("What has changed for the clinic  APP lately?", ["Clinic app"]),
            ("Is my Clinic app's launch at risk?", ["Clinic app"]),
            ("What was said about clinics?", []),  # "AI" is not in "said"
            ("Who was the last samurai?", []),
            ("How does AI affect the Clinic app?", ["Clinic app", "AI"]),
        ],
    )
    def test_a_stake_is_named_by_its_whole_name(self, question, names) -> None:
        assert [s.name for s in named_stakes(question, self.CONFIG)[0]] == names

    def test_one_that_ended_is_told_apart(self) -> None:
        watched, ended = named_stakes("And the Old shop?", self.CONFIG, date(2026, 12, 1))
        assert (watched, [s.name for s in ended]) == ([], ["Old shop"])


class Planner(FakeLLM):
    """Plans through the shared code, keeping what a provider would be sent."""

    def __init__(self, terms=(), fail_plan=False) -> None:
        super().__init__()
        self.terms, self.fail_plan = list(terms), fail_plan
        self.sent: list[tuple[str, str]] = []

    def plan_question(self, question, config) -> QuestionPlan:
        def request(system, prompt, model):
            self.sent.append((system, prompt))
            if self.fail_plan:
                raise TimeoutError("down")
            return {
                "terms": self.terms,
                "areas": [],
                "focus_area": "none",
                "since_days": 0,
                "wants_suggestions": False,
            }

        config = {**config, "retry_max_attempts": 1}
        return plan_with(question, config, "m", request, lambda r: r, lambda *_: None)


class TestAsking:
    @pytest.fixture()
    def asked(self, setup) -> Setup:
        """One article is about something the stake depends on, by another name."""
        setup.deliver(
            _article(3, title="Stripe raises its fees"), _article(4, title="Kilns recalled")
        )
        setup.build()
        return setup

    def _selected(self, llm: FakeLLM) -> list[str]:
        return [a.title for _, articles in llm.questions for a in articles]

    @pytest.mark.parametrize("planning", ["on", "failed", "off"])
    def test_the_search_uses_what_the_stake_depends_on(
        self, asked, tmp_path, planning
    ) -> None:
        """@AC-coverage-9: with or without a plan"""
        if planning == "off":
            asked = Setup(tmp_path, **{**asked.config, "kb_ask_plan": False})
        llm = Planner(fail_plan=planning == "failed")
        assert asked.ask("Anything on the Clinic app?", llm).exit_code == 0
        assert "Stripe raises its fees" in self._selected(llm)

    def test_the_planning_call_is_told_of_the_stake_named(self, asked) -> None:
        llm = Planner()
        asked.ask("Anything on the Clinic app?", llm)
        [(system, prompt)] = llm.sent
        assert (
            '<stake number="1">\n<name>Clinic app</name>\n'
            "<about>Telemedicine &lt;b&gt;for&lt;/b&gt; clinics</about>\n"
            "<depends_on>Device rules; Stripe</depends_on>\n</stake>"
        ) in prompt
        assert "a new duty" not in prompt and "Old shop" not in prompt
        assert "at stake" in system and system.endswith(QUESTION_NOTICE)

    def test_a_question_that_names_none_sends_none(self, asked) -> None:
        """Do not send a stake the question does not name."""
        llm = Planner()
        asked.ask("What do Kilns cost?", llm)
        assert llm.sent == [
            (
                PLAN_SYSTEM,
                "Call the plan_search tool.\n\n<question>What do Kilns cost?</question>",
            )
        ]

    def test_an_ended_stake_is_searched_for_but_not_sent(self, asked) -> None:
        llm = Planner()
        asked.ask("Whatever became of the Old shop?", llm)
        [(system, prompt)] = llm.sent
        assert system == PLAN_SYSTEM and "<stake" not in prompt
        assert self._selected(llm) == ["Kilns recalled"]

    def test_verbose_never_logs_the_stake(self, asked, caplog) -> None:
        """Provider SDKs log whole requests at DEBUG."""

        class Chatty(Planner):
            def plan_question(self, question, config):
                logging.getLogger("provider.sdk").debug("sending Device rules")
                return super().plan_question(question, config)

        root = logging.getLogger()
        before = root.level
        try:
            root.setLevel(logging.DEBUG)
            asked.ask("Anything on the Clinic app?", Chatty())
            assert "Device rules" not in caplog.text
            root.setLevel(logging.DEBUG)
            asked.ask("What do Kilns cost?", Chatty())
            assert "Device rules" in caplog.text  # as before, without a stake named
        finally:
            root.setLevel(before)

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Marking stakes in the scoring call (ADR-0034, TASK-112).

@AC-impact-2: an article below the threshold keeps its marks.
@AC-impact-9: without stakes the prompt and the tool are what they were.
"""

import copy
import json
import logging
import sys
from importlib import reload
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.llm._mark import MARKS_SCHEMA, with_marks, with_stakes
from src.dailyscout.llm._shared import (
    FILTER_SYSTEM,
    UNTRUSTED_NOTICE,
    apply_scores_to_batch,
    build_filter_system,
)
from src.dailyscout.models import NewsArticle, Stake

CLINIC = Stake("Clinic app", "Telemedicine <for> clinics", ("Device rules", "Payments"))
MOVE = Stake("Moving house", "Buying a flat", changes_if=("SECRET-CHANGE",))
STAKES = [CLINIC, MOVE]
CONFIG = {
    "batch_sleep_seconds": 0,
    "retry_max_attempts": 1,
    "stakes": [
        {"name": "Clinic app", "about": "Telemedicine", "depends_on": ["Device rules"]},
        {"name": "Moving house", "about": "Buying a flat"},
        {"name": "Old plan", "about": "ENDED-STAKE", "until": "2020-01-01"},
    ],
}


def _articles(count: int = 2) -> list[NewsArticle]:
    return [
        NewsArticle(f"T{n}", f"https://example.org/{n}", "d", "2026-12-25", "S", "EMEA")
        for n in range(1, count + 1)
    ]


def _entry(number: int, stakes=(), score=8, category="Tech") -> dict:
    return {
        "article_number": number,
        "score": score,
        "category": category,
        "reasoning": "r",
        "stakes": list(stakes) if isinstance(stakes, (list, tuple)) else stakes,
    }


class TestPrompt:
    def test_stakes_are_listed_by_number_with_what_they_rest_on(self) -> None:
        system = with_stakes(FILTER_SYSTEM, STAKES)
        assert (
            '<stake number="1">\n<name>Clinic app</name>\n'
            "<about>Telemedicine &lt;for&gt; clinics</about>\n"
            "<depends_on>Device rules; Payments</depends_on>\n</stake>" in system
        )
        assert (
            '<stake number="2">\n<name>Moving house</name>\n<about>Buying a flat</about>\n</stake>'
            in system
        )
        assert "SECRET-CHANGE" not in system

    @pytest.mark.parametrize("config", [{}, {"profile": {"role": "CTO"}}])
    def test_the_scoring_instructions_stay_and_the_notice_still_ends_it(
        self, config
    ) -> None:
        base = build_filter_system(config)
        system = with_stakes(base, STAKES)
        assert system.startswith(base.removesuffix(UNTRUSTED_NOTICE).rstrip())
        assert system.endswith(UNTRUSTED_NOTICE)
        assert system.count(UNTRUSTED_NOTICE) == 1

    def test_the_score_is_said_to_be_separate(self) -> None:
        assert "never raise or lower a score" in with_stakes(FILTER_SYSTEM, STAKES)

    def test_without_stakes_prompt_and_schema_are_returned_as_given(self) -> None:
        """@AC-impact-9"""
        schema: dict = {"properties": {}}
        assert with_stakes(FILTER_SYSTEM, []) is FILTER_SYSTEM
        assert with_marks(schema, []) is schema

    def test_the_tool_schema_is_copied_not_changed(self) -> None:
        item = {"properties": {"score": {"type": "integer"}}, "required": ["score"]}
        schema = {"properties": {"results": {"items": item}}}
        before = copy.deepcopy(schema)
        marked = with_marks(schema, STAKES)["properties"]["results"]["items"]
        assert schema == before
        assert marked["properties"]["stakes"] == MARKS_SCHEMA
        assert marked["required"] == ["score", "stakes"]


class TestMarks:
    def test_an_article_keeps_its_marks_whatever_its_score(self) -> None:
        """@AC-impact-2"""
        low, skipped, kept = batch = _articles(3)
        passed = apply_scores_to_batch(
            batch,
            [
                _entry(1, [1], score=1),
                _entry(2, [2], category="Skip"),
                _entry(3, [2, 1]),
            ],
            5,
            STAKES,
        )
        assert passed == [kept]
        assert low.stakes == ["Clinic app"] and skipped.stakes == ["Moving house"]
        assert kept.stakes == ["Clinic app", "Moving house"]

    def test_marks_survive_a_score_that_is_not_usable(self) -> None:
        [article] = batch = _articles(1)
        assert apply_scores_to_batch(batch, [_entry(1, [1], score=99)], 5, STAKES) == []
        assert article.stakes == ["Clinic app"]

    def test_numbers_that_were_not_listed_are_dropped_and_logged(self, caplog) -> None:
        [article] = batch = _articles(1)
        with caplog.at_level(logging.WARNING):
            apply_scores_to_batch(
                batch, [_entry(1, [0, 3, -1, True, "1", 1.5, 2.0, 2])], 5, STAKES
            )
        assert article.stakes == ["Moving house"]
        assert caplog.text.count("no such stake") == 6

    @pytest.mark.parametrize("raw", [None, "1", {"1": True}])
    def test_marks_that_are_not_a_list_cost_nothing_else(self, raw, caplog) -> None:
        [article] = batch = _articles(1)
        assert apply_scores_to_batch(batch, [_entry(1, raw)], 5, STAKES) == [article]
        assert article.stakes == [] and "not a list" in caplog.text

    def test_without_stakes_an_answer_cannot_mark_anything(self, caplog) -> None:
        [article] = batch = _articles(1)
        apply_scores_to_batch(batch, [_entry(1, [1])], 5)
        assert article.stakes == [] and caplog.text == ""


ANSWER = {"results": [_entry(1, [1], score=1), _entry(2, [2, 7])]}


def _score_with(provider: str, config: dict) -> tuple[list[NewsArticle], str, dict]:
    """Score two articles; return them, the system prompt and the item schema."""
    module = {"claude": "anthropic", "openai": "openai", "litellm": "litellm"}[provider]
    with patch.dict(sys.modules, {module: MagicMock()}):
        mod = __import__(f"src.dailyscout.llm.{provider}", fromlist=["x"])
        reload(mod)
        if provider == "claude":
            adapter = mod.ClaudeAdapter(api_key="k")
        elif provider == "openai":
            adapter = mod.OpenAIAdapter(api_key="k")
        else:
            adapter = mod.LiteLLMAdapter()
    client = MagicMock()
    articles = _articles()
    if provider == "claude":
        adapter._client = client
        create = client.messages.create
        block = SimpleNamespace(type="tool_use", name="score_articles", input=ANSWER)
        create.return_value = SimpleNamespace(content=[block], usage=None)
        adapter.filter_and_categorize(articles, config)
        sent = create.call_args.kwargs
        return articles, sent["system"], sent["tools"][0]["input_schema"]
    if provider == "openai":
        adapter._client = client
        create = client.responses.create
        call = SimpleNamespace(
            type="function_call", name="score_articles", arguments=json.dumps(ANSWER)
        )
        create.return_value = SimpleNamespace(output=[call], usage=None)
        adapter.filter_and_categorize(articles, config)
        sent = create.call_args.kwargs
        return articles, sent["instructions"], sent["tools"][0]["parameters"]
    adapter._litellm = client
    create = client.completion
    call = SimpleNamespace(function=SimpleNamespace(arguments=json.dumps(ANSWER)))
    choice = SimpleNamespace(message=SimpleNamespace(tool_calls=[call]))
    create.return_value = SimpleNamespace(choices=[choice], usage=None)
    adapter.filter_and_categorize(articles, config)
    sent = create.call_args.kwargs
    return (
        articles,
        sent["messages"][0]["content"],
        sent["tools"][0]["function"]["parameters"],
    )


@pytest.mark.parametrize("provider", ["claude", "openai", "litellm"])
class TestAdapters:
    def test_stakes_are_asked_for_and_marked(self, provider) -> None:
        (low, high), system, schema = _score_with(provider, CONFIG)
        item = schema["properties"]["results"]["items"]
        assert "stakes" in item["properties"] and "stakes" in item["required"]
        assert '<stake number="2">\n<name>Moving house</name>' in system
        assert "ENDED-STAKE" not in system
        assert low.stakes == ["Clinic app"] and high.stakes == ["Moving house"]

    def test_without_stakes_nothing_is_asked(self, provider) -> None:
        """@AC-impact-9"""
        plain = {k: v for k, v in CONFIG.items() if k != "stakes"}
        (low, high), system, schema = _score_with(provider, plain)
        assert system == build_filter_system(plain)
        assert "stakes" not in schema["properties"]["results"]["items"]["properties"]
        assert low.stakes == high.stakes == []


@pytest.mark.parametrize("with_them", [True, False])
def test_gemini_asks_for_marks_only_with_stakes(with_them) -> None:
    """@AC-impact-9, with the provider's own schema types."""
    types = pytest.importorskip("google.genai.types")
    import src.dailyscout.llm.gemini as mod

    reload(mod)
    adapter = mod.GeminiAdapter(api_key="k")
    adapter._client = MagicMock()
    results = [
        {**e, "article_number": float(e["article_number"])} for e in ANSWER["results"]
    ]
    part = SimpleNamespace(function_call=SimpleNamespace(args={"results": results}))
    content = SimpleNamespace(content=SimpleNamespace(parts=[part]))
    create = adapter._client.models.generate_content
    create.return_value = SimpleNamespace(candidates=[content], usage_metadata=None)
    low, high = articles = _articles()
    config = CONFIG if with_them else {**CONFIG, "stakes": []}
    adapter.filter_and_categorize(articles, config)

    sent = create.call_args.kwargs["config"]
    declared = sent.tools[0].function_declarations[0].parameters
    item = declared.properties["results"].items
    assert isinstance(item, types.Schema)
    assert ("stakes" in item.properties) is with_them
    assert ("stakes" in item.required) is with_them
    assert ("<stake " in sent.system_instruction) is with_them
    assert low.stakes == (["Clinic app"] if with_them else [])
    assert high.stakes == (["Moving house"] if with_them else [])

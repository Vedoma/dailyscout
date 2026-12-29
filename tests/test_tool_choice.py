# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for llm/_tool_choice.py: force a tool call, or ask for it (#617)."""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from src.dailyscout.default_models import DEFAULT_MODELS
from src.dailyscout.llm._tool_choice import ToolChoice
from src.dailyscout.models import NewsArticle

SCORE = {"article_number": 1, "score": 8, "category": "Tech", "reasoning": "r"}


class Refused(Exception):
    """An SDK's error for a refused request, which carries the HTTP status."""

    def __init__(self, status: int, text: str = "refused") -> None:
        super().__init__(text)
        self.status_code = status


class TestToolChoice:
    def test_a_model_that_can_be_forced_is_forced(self):
        forced, asked = MagicMock(return_value="yes"), MagicMock()
        assert ToolChoice().call("m", forced, asked) == "yes"
        asked.assert_not_called()

    def test_a_model_that_refuses_is_asked_and_remembered(self):
        forced = MagicMock(side_effect=Refused(400))
        asked = MagicMock(return_value="yes")
        choice = ToolChoice()
        assert [choice.call("m", forced, asked) for _ in range(3)] == ["yes"] * 3
        assert forced.call_count == 1 and asked.call_count == 3

    def test_one_models_refusal_says_nothing_about_another(self):
        choice = ToolChoice()
        choice.call("a", MagicMock(side_effect=Refused(400)), MagicMock())
        forced = MagicMock(return_value="forced")
        assert choice.call("b", forced, MagicMock()) == "forced"

    def test_a_model_known_to_refuse_is_never_forced(self):
        forced, asked = MagicMock(), MagicMock(return_value="yes")
        assert ToolChoice(refusing=["m"]).call("m", forced, asked) == "yes"
        forced.assert_not_called()

    @pytest.mark.parametrize("error", [Refused(404), Refused(429), OSError("down")])
    def test_other_failures_are_raised_without_asking(self, error):
        asked = MagicMock()
        with pytest.raises(type(error)):
            ToolChoice().call("m", MagicMock(side_effect=error), asked)
        asked.assert_not_called()

    def test_a_request_wrong_in_another_way_is_not_remembered_as_a_refusal(self):
        forced = MagicMock(side_effect=Refused(400))
        asked = MagicMock(side_effect=Refused(400, "no credit"))
        choice = ToolChoice()
        for _ in range(2):
            with pytest.raises(Refused, match="no credit"):
                choice.call("m", forced, asked)
        assert forced.call_count == 2


def _article() -> NewsArticle:
    return NewsArticle("T", "https://e.com/1", "D", "2026-12-01", "S", "EMEA")


def _claude():
    from src.dailyscout.llm.claude import ClaudeAdapter

    adapter = ClaudeAdapter(api_key="k")
    adapter._client = MagicMock()
    block = SimpleNamespace(
        type="tool_use", name="score_articles", input={"results": [SCORE]}
    )
    thinking = SimpleNamespace(type="thinking", thinking="")
    response = SimpleNamespace(content=[thinking, block], usage=None)
    return adapter, adapter._client.messages.create, response


def _openai():
    pytest.importorskip("openai")
    from src.dailyscout.llm.openai import OpenAIAdapter

    adapter = OpenAIAdapter(api_key="k")
    adapter._client = MagicMock()
    call = SimpleNamespace(
        type="function_call",
        name="score_articles",
        arguments=json.dumps({"results": [SCORE]}),
    )
    response = SimpleNamespace(output=[call], usage=None)
    return adapter, adapter._client.responses.create, response


def _litellm():
    pytest.importorskip("litellm")
    from src.dailyscout.llm.litellm import LiteLLMAdapter

    adapter = LiteLLMAdapter()
    adapter._litellm = MagicMock()
    function = SimpleNamespace(
        name="score_articles", arguments=json.dumps({"results": [SCORE]})
    )
    message = SimpleNamespace(tool_calls=[SimpleNamespace(function=function)])
    response = SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=None)
    return adapter, adapter._litellm.completion, response


@pytest.mark.parametrize("build", [_claude, _openai, _litellm])
def test_every_adapter_asks_a_model_that_refuses_to_be_forced(build):
    """One refused request, then the answer; the next batch asks straight away."""
    adapter, create, response = build()

    def answer(**sent):
        if sent["tool_choice"] not in ("auto",) and "auto" not in sent["tool_choice"].values():
            raise Refused(400, 'tool_choice: type "tool" and "any" are not supported')
        return response

    create.side_effect = answer
    config = {"model": "new", "batch_size": 1, "batch_sleep_seconds": 0, "retry_max_attempts": 1}

    scored = adapter.filter_and_categorize([_article(), _article()], config)

    assert [a.relevance_score for a in scored] == [8, 8]
    assert create.call_count == 3
    prompts = json.dumps(create.call_args.kwargs, default=str)
    assert "call the score_articles" in prompts  # asked for by name


def test_the_default_claude_model_is_asked_and_has_room_to_think():
    adapter, create, response = _claude()
    create.return_value = response
    config = {"model": DEFAULT_MODELS["claude"], "batch_sleep_seconds": 0}

    assert len(adapter.filter_and_categorize([_article()], config)) == 1

    (call,) = create.call_args_list  # no refused request first
    assert call.kwargs["tool_choice"] == {
        "type": "auto",
        "disable_parallel_tool_use": True,
    }
    assert call.kwargs["max_tokens"] >= 16_000

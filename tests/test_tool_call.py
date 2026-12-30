# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""``_tool_call`` is the same contract in the four built-in adapters (ADR-0037).

It is internal: the adapters' own calls use it, and so does the evaluation of
citations, which needs one tool call from whichever provider is configured.
"""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from src.dailyscout.llm.base import LLMAdapter

PARAMETERS = {
    "type": "object",
    "properties": {
        "supported": {"type": "boolean"},
        "missing": {"type": "string", "maxLength": 200},
    },
    "required": ["supported", "missing"],
}
ANSWER = {"supported": False, "missing": "the date"}


def _claude(answer):
    from src.dailyscout.llm.claude import ClaudeAdapter

    adapter = ClaudeAdapter(api_key="k")
    adapter._client = MagicMock()
    call = SimpleNamespace(type="tool_use", name="judge", input=answer)
    adapter._client.messages.create.return_value = SimpleNamespace(
        content=[SimpleNamespace(type="thinking"), *([call] if answer else [])]
    )
    return adapter, adapter._client.messages.create


def _openai(answer):
    from src.dailyscout.llm.openai import OpenAIAdapter

    adapter = OpenAIAdapter(api_key="k")
    adapter._client = MagicMock()
    call = SimpleNamespace(
        type="function_call", name="judge", arguments=json.dumps(answer)
    )
    adapter._client.responses.create.return_value = SimpleNamespace(
        output=[SimpleNamespace(type="reasoning"), *([call] if answer else [])]
    )
    return adapter, adapter._client.responses.create


def _litellm(answer):
    from src.dailyscout.llm.litellm import LiteLLMAdapter

    adapter = LiteLLMAdapter()
    adapter._litellm = MagicMock()
    function = SimpleNamespace(name="judge", arguments=json.dumps(answer))
    message = SimpleNamespace(
        tool_calls=[SimpleNamespace(function=function)] if answer else None
    )
    adapter._litellm.completion.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=message)]
    )
    return adapter, adapter._litellm.completion


def _gemini(answer):
    from src.dailyscout.llm.gemini import GeminiAdapter

    adapter = GeminiAdapter(api_key="k")
    adapter._client = MagicMock()
    call = SimpleNamespace(name="judge", args=answer) if answer else None
    part = SimpleNamespace(function_call=call)
    adapter._client.models.generate_content.return_value = SimpleNamespace(
        candidates=[SimpleNamespace(content=SimpleNamespace(parts=[part]))]
    )
    return adapter, adapter._client.models.generate_content


ADAPTERS = [_claude, _openai, _litellm, _gemini]


@pytest.mark.parametrize("build", ADAPTERS)
def test_it_sends_the_tool_the_prompts_and_the_model(build):
    adapter, create = build(ANSWER)
    request, _ = adapter._tool_call("judge", "Judge it.", PARAMETERS)
    request("the system", "the prompt", "a-model")
    create.assert_called_once()
    sent = create.call_args.kwargs
    assert sent["model"] == "a-model"
    # Google's types print themselves shortened, so they are dumped instead.
    everything = json.dumps(sent, default=lambda o: o.model_dump(mode="json"))
    for part in ("the prompt", '"judge"', "Judge it.", '"missing"'):
        assert part in everything
    system = {
        _claude: lambda: sent["system"],
        _openai: lambda: sent["instructions"],
        _litellm: lambda: sent["messages"][0]["content"],
        _gemini: lambda: sent["config"].system_instruction,
    }[build]
    assert system() == "the system"


@pytest.mark.parametrize("build", ADAPTERS)
def test_it_reads_what_the_model_passed_to_the_tool(build):
    adapter, _ = build(ANSWER)
    request, parse = adapter._tool_call("judge", "Judge it.", PARAMETERS)
    assert parse(request("s", "p", "m")) == ANSWER


@pytest.mark.parametrize("build", ADAPTERS)
def test_an_answer_without_the_tool_is_none(build):
    adapter, _ = build(None)
    request, parse = adapter._tool_call("judge", "Judge it.", PARAMETERS)
    assert parse(request("s", "p", "m")) is None


def test_it_is_not_part_of_the_public_interface():
    """A third-party adapter neither needs it nor is broken by it (ADR-0018)."""
    assert not hasattr(LLMAdapter, "_tool_call")

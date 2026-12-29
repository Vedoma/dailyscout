# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The OpenAI and LiteLLM adapters over a mocked client, for tests of both.

They ask the same question in two shapes: OpenAI's Responses API and the Chat
Completions shape LiteLLM uses for every provider.
"""

import json
import sys
from importlib import reload
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch


def adapter_answering(provider: str, tool: str, answer: dict) -> tuple[Any, MagicMock]:
    """The *provider*'s adapter, whose model calls *tool*, and the mocked call."""
    response = MagicMock()
    with patch.dict(sys.modules, {provider: MagicMock()}):
        if provider == "openai":
            import src.dailyscout.llm.openai as mod

            reload(mod)
            adapter = mod.OpenAIAdapter(api_key="k")
            adapter._client = MagicMock()
            create = adapter._client.responses.create
            response.output = [
                SimpleNamespace(type="reasoning"),
                SimpleNamespace(
                    type="function_call", name=tool, arguments=json.dumps(answer)
                ),
            ]
            response.usage = SimpleNamespace(input_tokens=10, output_tokens=5)
        else:
            import src.dailyscout.llm.litellm as mod

            reload(mod)
            adapter = mod.LiteLLMAdapter()
            adapter._litellm = MagicMock()
            create = adapter._litellm.completion
            function = SimpleNamespace(name=tool, arguments=json.dumps(answer))
            message = SimpleNamespace(tool_calls=[SimpleNamespace(function=function)])
            response.choices = [SimpleNamespace(message=message)]
            response.usage = SimpleNamespace(prompt_tokens=10, completion_tokens=5)
    create.return_value = response
    return adapter, create


def assert_forced(provider: str, create: MagicMock, tool: str, system: str, schema: dict):
    """The last request forced *tool*, with this *system* prompt and *schema*."""
    sent = create.call_args.kwargs
    if provider == "openai":
        assert sent["tool_choice"] == {"type": "function", "name": tool}
        assert sent["instructions"] == system
        assert sent["tools"][0]["parameters"] == schema
        assert sent["store"] is False
    else:
        assert sent["tool_choice"] == {"type": "function", "function": {"name": tool}}
        assert sent["messages"][0] == {"role": "system", "content": system}
        assert sent["tools"][0]["function"]["parameters"] == schema

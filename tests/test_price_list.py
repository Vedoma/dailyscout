# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Reading the community price list and matching models (TASK-085, ADR-0029).

@AC-prices-2, @AC-prices-3, @AC-prices-4. The list below copies the shape of
LiteLLM's entries, including the same model priced once per host.
"""

import json
import math
from datetime import datetime, timezone
from unittest.mock import patch

import pytest
import requests

from src.dailyscout import price_list as pl
from src.dailyscout.price_list import (
    PRICE_LIST_URL,
    PriceList,
    PriceListError,
    read_price_list,
    suggest,
)

READ_AT = datetime(2026, 12, 9, 10, 14, tzinfo=timezone.utc)

ENTRIES = {
    "sample_spec": {
        "input_cost_per_token": 0.0,
        "litellm_provider": "one of the providers",
    },
    "claude-haiku-5-5": {
        "litellm_provider": "anthropic",
        "input_cost_per_token": 1e-07,
        "output_cost_per_token": 5e-07,
        "input_cost_per_token_above_100k_tokens": 5e-07,
        "output_cost_per_token_above_100k_tokens": 2.5e-06,
        "input_cost_per_token_above_100k_tokens_batches": 2.5e-07,
    },
    "claude-sonnet-5-5": {
        "litellm_provider": "anthropic",
        "input_cost_per_token": 2e-06,
        "output_cost_per_token": 1e-05,
    },
    # The same model on other hosts, at other prices.
    "us.anthropic.claude-sonnet-5-5": {
        "litellm_provider": "bedrock",
        "input_cost_per_token": 2.2e-06,
        "output_cost_per_token": 1.1e-05,
    },
    "vertex_ai/claude-sonnet-5-5": {
        "litellm_provider": "vertex_ai-anthropic_models",
        "input_cost_per_token": 2.2e-06,
        "output_cost_per_token": 1.1e-05,
    },
    "gpt-5": {
        "litellm_provider": "openai",
        "input_cost_per_token": 1.25e-06,
        "output_cost_per_token": 1e-05,
    },
    # Bare is Vertex AI's; Google AI Studio's is under gemini/.
    "gemini-2.5-flash": {
        "litellm_provider": "vertex_ai-language-models",
        "input_cost_per_token": 9e-07,
        "output_cost_per_token": 9e-06,
    },
    "gemini/gemini-2.5-flash": {
        "litellm_provider": "gemini",
        "input_cost_per_token": 3e-07,
        "output_cost_per_token": 2.5e-06,
    },
    "broken-negative": {
        "litellm_provider": "anthropic",
        "input_cost_per_token": -1e-06,
        "output_cost_per_token": 1e-05,
    },
    "broken-text": {
        "litellm_provider": "anthropic",
        "input_cost_per_token": "0.000002",
        "output_cost_per_token": 1e-05,
    },
    "broken-missing": {"litellm_provider": "anthropic", "input_cost_per_token": 1e-06},
    "broken-bool": {
        "litellm_provider": "anthropic",
        "input_cost_per_token": True,
        "output_cost_per_token": 1e-05,
    },
}

LIST = PriceList(ENTRIES, PRICE_LIST_URL, READ_AT)


def _config(*models, provider="claude", prices=None):
    config = {"llm_provider": provider, "model": models[0]}
    if len(models) > 1:
        config["model_filter"] = models[0]
        config["model_summarize"] = models[1]
    if prices is not None:
        config["prices"] = {"currency": "USD", "models": prices}
    return config


class TestMatching:
    def test_each_configured_model_gets_its_per_million_price(self):
        result = suggest(_config("claude-haiku-5-5", "claude-sonnet-5-5"), LIST)

        assert [(s.model, s.input, s.output) for s in result.suggested] == [
            ("claude-haiku-5-5", 0.1, 0.5),
            ("claude-sonnet-5-5", 2.0, 10.0),
        ]
        assert result.unknown == {}
        assert (result.url, result.read_at) == (PRICE_LIST_URL, READ_AT)

    def test_a_model_used_for_both_steps_is_suggested_once(self):
        result = suggest(_config("claude-sonnet-5-5"), LIST)
        assert [s.model for s in result.suggested] == ["claude-sonnet-5-5"]

    def test_only_the_configured_provider_s_entry_matches(self):
        """A Claude key is priced at Anthropic's rate, never Bedrock's or Vertex's."""
        sonnet = suggest(_config("claude-sonnet-5-5"), LIST).suggested[0]
        assert (sonnet.input, sonnet.output) == (2.0, 10.0)

    def test_gemini_matches_ai_studio_not_the_bare_vertex_entry(self):
        result = suggest(_config("gemini-2.5-flash", provider="gemini"), LIST)
        assert [(s.input, s.output) for s in result.suggested] == [(0.3, 2.5)]

    def test_openai_matches_its_bare_entry(self):
        result = suggest(_config("gpt-5", provider="openai"), LIST)
        assert [(s.input, s.output) for s in result.suggested] == [(1.25, 10.0)]

    def test_a_model_under_another_provider_is_not_matched(self):
        """@AC-prices-2: gpt-5 configured for Claude is not Anthropic's."""
        result = suggest(_config("gpt-5"), LIST)
        assert result.suggested == []
        assert result.unknown == {"gpt-5": "not in the list"}

    def test_litellm_takes_the_exact_entry(self):
        result = suggest(
            _config("vertex_ai/claude-sonnet-5-5", provider="litellm"), LIST
        )
        assert [(s.input, s.output) for s in result.suggested] == [(2.2, 11.0)]

    def test_litellm_resolves_a_provider_prefix_the_list_keeps_bare(self):
        result = suggest(
            _config("anthropic/claude-sonnet-5-5", provider="litellm"), LIST
        )
        assert [(s.model, s.input) for s in result.suggested] == [
            ("anthropic/claude-sonnet-5-5", 2.0)
        ]

    def test_litellm_matches_a_host_s_family_of_providers(self):
        """The list files Bedrock's entries under ``bedrock_converse``."""
        entries = {
            "us.anthropic.claude-sonnet-5-5": {
                "litellm_provider": "bedrock_converse",
                "input_cost_per_token": 2.2e-06,
                "output_cost_per_token": 1.1e-05,
            }
        }
        result = suggest(
            _config("bedrock/us.anthropic.claude-sonnet-5-5", provider="litellm"),
            PriceList(entries, PRICE_LIST_URL, READ_AT),
        )
        assert [(s.input, s.output) for s in result.suggested] == [(2.2, 11.0)]

    def test_azure_and_azure_ai_are_different_hosts(self):
        entries = {
            "gpt-5": {
                "litellm_provider": "azure_ai",
                "input_cost_per_token": 1e-06,
                "output_cost_per_token": 1e-06,
            }
        }
        result = suggest(
            _config("azure/gpt-5", provider="litellm"),
            PriceList(entries, PRICE_LIST_URL, READ_AT),
        )
        assert result.suggested == []

    def test_litellm_does_not_take_another_provider_s_bare_entry(self):
        result = suggest(_config("gemini/gpt-5", provider="litellm"), LIST)
        assert result.unknown == {"gemini/gpt-5": "not in the list"}


class TestUnknownModels:
    def test_a_model_the_list_does_not_know_is_named(self):
        """@AC-prices-2."""
        result = suggest(_config("claude-sonnet-5-5", "gpt-x"), LIST)
        assert [s.model for s in result.suggested] == ["claude-sonnet-5-5"]
        assert result.unknown == {"gpt-x": "not in the list"}

    @pytest.mark.parametrize(
        "model", ["broken-negative", "broken-text", "broken-missing", "broken-bool"]
    )
    def test_an_unusable_price_is_never_suggested(self, model):
        result = suggest(_config(model), LIST)
        assert result.suggested == []
        assert result.unknown == {
            model: "the list has no usable input and output price"
        }

    @pytest.mark.parametrize("value", [math.inf, math.nan])
    def test_a_non_finite_price_is_never_suggested(self, value):
        entries = {
            "m": {
                "litellm_provider": "anthropic",
                "input_cost_per_token": value,
                "output_cost_per_token": 1e-06,
            }
        }
        result = suggest(_config("m"), PriceList(entries, PRICE_LIST_URL, READ_AT))
        assert result.suggested == []

    def test_an_entry_that_is_not_an_object_is_unknown(self):
        entries = {"m": "free", "anthropic/m": ["x"]}
        result = suggest(_config("m"), PriceList(entries, PRICE_LIST_URL, READ_AT))
        assert result.unknown == {"m": "not in the list"}


class TestLongContext:
    def test_a_higher_price_for_long_prompts_is_flagged(self):
        haiku, sonnet = suggest(
            _config("claude-haiku-5-5", "claude-sonnet-5-5"), LIST
        ).suggested
        assert haiku.long_context_above == 100
        assert sonnet.long_context_above is None

    def test_batch_and_other_variants_are_not_tiers(self):
        entries = {
            "m": {
                "litellm_provider": "anthropic",
                "input_cost_per_token": 1e-06,
                "output_cost_per_token": 1e-06,
                "input_cost_per_token_above_200k_tokens_batches": 1e-06,
            }
        }
        (only,) = suggest(
            _config("m"), PriceList(entries, PRICE_LIST_URL, READ_AT)
        ).suggested
        assert only.long_context_above is None


class TestConfiguredPrices:
    def test_a_differing_configured_price_is_reported(self):
        """@AC-prices-3."""
        config = _config(
            "claude-sonnet-5-5",
            prices={"claude-sonnet-5-5": {"input": 3.0, "output": 15.0}},
        )
        (sonnet,) = suggest(config, LIST).suggested
        assert sonnet.configured == {"input": 3.0, "output": 15.0}
        assert sonnet.differs

    def test_an_equal_configured_price_does_not_differ(self):
        config = _config(
            "claude-haiku-5-5",
            prices={"claude-haiku-5-5": {"input": 0.1, "output": 0.5}},
        )
        (haiku,) = suggest(config, LIST).suggested
        assert not haiku.differs

    def test_an_unpriced_model_does_not_differ(self):
        (sonnet,) = suggest(_config("claude-sonnet-5-5", prices={}), LIST).suggested
        assert sonnet.configured is None
        assert not sonnet.differs

    def test_the_configuration_is_not_changed(self):
        config = _config("claude-sonnet-5-5", prices={})
        before = json.dumps(config, sort_keys=True)
        suggest(config, LIST)
        assert json.dumps(config, sort_keys=True) == before


class _Response:
    def __init__(self, body=b"", status=200):
        self._body, self.status_code = body, status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} Client Error")

    def iter_content(self, size):
        for start in range(0, len(self._body), size):
            yield self._body[start : start + size]


class TestReading:
    def test_the_list_is_read_once_with_a_timeout(self):
        body = json.dumps(ENTRIES).encode()
        with patch.object(pl.requests, "get", return_value=_Response(body)) as get:
            result = read_price_list(now=READ_AT)

        assert result.entries == ENTRIES
        assert (result.url, result.read_at) == (PRICE_LIST_URL, READ_AT)
        get.assert_called_once()
        assert get.call_args.args == (PRICE_LIST_URL,)
        assert get.call_args.kwargs["timeout"] == pl.SOCKET_TIMEOUT_SECONDS

    def test_an_unreachable_list_says_why(self):
        """@AC-prices-4."""
        with patch.object(
            pl.requests, "get", side_effect=requests.ConnectionError("no route")
        ):
            with pytest.raises(
                PriceListError, match="Could not read the price list.*no route"
            ):
                read_price_list()

    def test_a_refused_request_says_why(self):
        with patch.object(pl.requests, "get", return_value=_Response(status=404)):
            with pytest.raises(PriceListError, match="404"):
                read_price_list()

    def test_a_list_that_is_not_json_is_an_error(self):
        """@AC-prices-4."""
        with patch.object(
            pl.requests, "get", return_value=_Response(b"<html>moved</html>")
        ):
            with pytest.raises(PriceListError, match="is not JSON"):
                read_price_list()

    def test_a_list_that_is_not_an_object_is_an_error(self):
        with patch.object(pl.requests, "get", return_value=_Response(b"[1, 2]")):
            with pytest.raises(PriceListError, match="not a JSON object"):
                read_price_list()

    def test_an_oversized_answer_is_not_read(self):
        with patch.object(pl, "MAX_LIST_BYTES", 10):
            with patch.object(
                pl.requests, "get", return_value=_Response(b"{" + b" " * 64 + b"}")
            ):
                with pytest.raises(PriceListError, match="larger than"):
                    read_price_list()

    def test_a_list_that_never_finishes_is_abandoned(self):
        with patch.object(
            pl, "run_with_deadline", side_effect=TimeoutError("took too long")
        ):
            with pytest.raises(PriceListError, match="took too long"):
                read_price_list()

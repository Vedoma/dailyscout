# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Suggested prices from LiteLLM's community price list (ADR-0029).

No provider publishes its per-token prices through an API, but LiteLLM keeps a
public list of them. This reads that list when the reader asks for it, and
only then, and turns the entries for the configured models into suggestions:
per million tokens, as ``prices`` expects. Nothing here writes the
configuration, and no other module reads the list, so a run never fetches a
price (ADR-0026).

The list is a third party's file and is handled as untrusted input
(ADR-0019): it is parsed as JSON only, a price is used only when it is a
finite, non-negative number, and nothing from it is shown unless it belongs to
a configured model.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import requests

from . import __version__
from .cost import configured_models, model_prices
from .helpers import run_with_deadline

#: Where LiteLLM publishes the list. Moving it is a release (ADR-0029).
PRICE_LIST_URL = (
    "https://raw.githubusercontent.com/BerriAI/litellm/main/"
    "model_prices_and_context_window.json"
)

SOCKET_TIMEOUT_SECONDS = 10
DEADLINE_SECONDS = 30
#: The list is about 6 MB; a much larger answer is not the list.
MAX_LIST_BYTES = 32 * 1024 * 1024

#: Daily Scout's ``llm_provider`` → the provider the list names. A provider
#: from a plugin is looked for under its own name.
_LIST_PROVIDERS = {"claude": "anthropic", "openai": "openai", "gemini": "gemini"}

_TIER = re.compile(r"^(?:input|output)_cost_per_token_above_(\d+)k_tokens$")

_PER_MILLION = 1_000_000


class PriceListError(RuntimeError):
    """The list could not be read or parsed; the message says why, in one line."""


@dataclass(frozen=True)
class PriceList:
    """The list as read: its entries, where they came from and when."""

    entries: Mapping[str, Any]
    url: str
    read_at: datetime


@dataclass(frozen=True)
class Suggestion:
    """A suggested price for one configured model, per million tokens.

    Attributes:
        model: The model's name as configured.
        input: The list's input price.
        output: The list's output price.
        long_context_above: The smallest prompt size, in thousands of tokens,
            above which the list prices this model higher, or ``None``.
        configured: The price the configuration already has, or ``None``.
    """

    model: str
    input: float
    output: float
    long_context_above: int | None = None
    configured: Mapping[str, float] | None = None

    @property
    def differs(self) -> bool:
        """Whether a configured price disagrees with the suggestion."""
        if self.configured is None:
            return False
        return not (
            math.isclose(self.configured.get("input", -1.0), self.input, abs_tol=1e-9)
            and math.isclose(
                self.configured.get("output", -1.0), self.output, abs_tol=1e-9
            )
        )


@dataclass
class Suggestions:
    """What the list suggests for the configured models.

    Attributes:
        url: The list's address.
        read_at: When it was read, in UTC.
        suggested: A suggestion per model the list prices, in configuration
            order.
        unknown: Each configured model with no suggestion, and why.
    """

    url: str
    read_at: datetime
    suggested: list[Suggestion] = field(default_factory=list)
    unknown: dict[str, str] = field(default_factory=dict)


def _download(url: str) -> bytes:
    """The body at *url*, bounded in size."""
    headers = {
        "User-Agent": f"dailyscout/{__version__} (+https://github.com/Vedoma/dailyscout)"
    }
    with requests.get(
        url, timeout=SOCKET_TIMEOUT_SECONDS, headers=headers, stream=True
    ) as response:
        response.raise_for_status()
        body = b""
        for chunk in response.iter_content(256 * 1024):
            body += chunk
            if len(body) > MAX_LIST_BYTES:
                raise PriceListError(f"{url} is larger than 32 MB; not read.")
        return body


def read_price_list(
    url: str = PRICE_LIST_URL, now: datetime | None = None
) -> PriceList:
    """Read the list once (``@AC-prices-4``).

    Raises:
        PriceListError: It could not be read in time, or it is not a JSON
            object.
    """
    try:
        body = run_with_deadline(lambda: _download(url), DEADLINE_SECONDS, "price list")
    except PriceListError:
        raise
    except Exception as exc:
        raise PriceListError(f"Could not read the price list at {url}: {exc}") from None
    try:
        entries = json.loads(body)
    except ValueError as exc:
        raise PriceListError(f"The price list at {url} is not JSON: {exc}") from None
    if not isinstance(entries, dict):
        raise PriceListError(f"The price list at {url} is not a JSON object.")
    return PriceList(entries, url, now or datetime.now(timezone.utc))


def _price(value: Any) -> float | None:
    """*value* as a usable per-token price, or ``None``."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(value) or value < 0:
        return None
    return float(value)


def _host(provider: str) -> str:
    """The host a list provider name belongs to.

    The list splits some hosts into families - ``vertex_ai-anthropic_models``,
    ``bedrock_converse`` - that are priced by the same host.
    """
    return provider.split("-")[0].removesuffix("_converse")


def _entry(model: str, provider: str, entries: Mapping[str, Any]) -> Any:
    """The list's entry for *model* under *provider*, or ``None``.

    The list prices one model once per host - Bedrock regions, Vertex AI,
    resellers - so only the configured provider's own entry is a match. With
    ``litellm`` the model name is already the list's key; a prefixed name the
    list keeps bare, such as ``anthropic/claude-…``, matches the bare entry
    of that same provider, as LiteLLM itself resolves it.
    """
    if provider == "litellm":
        if model in entries:
            return entries[model]
        provider, _, model = model.partition("/")
        if not model:
            return None
        return _entry(model, provider, entries)
    listed = _LIST_PROVIDERS.get(provider, provider)
    for key in (model, f"{listed}/{model}"):
        entry = entries.get(key)
        if isinstance(entry, dict) and _host(str(entry.get("litellm_provider"))) == (
            _host(listed)
        ):
            return entry
    return None


def _long_context_above(entry: Mapping[str, Any]) -> int | None:
    """The smallest prompt size the list prices higher, in thousands of tokens."""
    sizes = [
        int(match.group(1))
        for key, value in entry.items()
        if (match := _TIER.match(key)) and _price(value) is not None
    ]
    return min(sizes) if sizes else None


def suggest(config: dict[str, Any], price_list: PriceList) -> Suggestions:
    """Suggest prices for the configured models from *price_list*.

    Pure: the same configuration and list always give the same suggestions.
    """
    provider = str(config.get("llm_provider", "claude"))
    configured = model_prices(config)
    result = Suggestions(price_list.url, price_list.read_at)
    for model in configured_models(config):
        entry = _entry(model, provider, price_list.entries)
        if not isinstance(entry, dict):
            result.unknown[model] = "not in the list"
            continue
        per_token_in = _price(entry.get("input_cost_per_token"))
        per_token_out = _price(entry.get("output_cost_per_token"))
        if per_token_in is None or per_token_out is None:
            result.unknown[model] = "the list has no usable input and output price"
            continue
        result.suggested.append(
            Suggestion(
                model=model,
                input=round(per_token_in * _PER_MILLION, 6),
                output=round(per_token_out * _PER_MILLION, 6),
                long_context_above=_long_context_above(entry),
                configured=configured.get(model),
            )
        )
    return result


def _number(value: float) -> str:
    """*value* as a short JSON number: ``0.1``, ``2``, ``1.25``."""
    return f"{value:g}"


def render(suggestions: Suggestions, config: dict[str, Any]) -> str:
    """The suggestions as plain text, with a ``prices`` block to paste.

    The block holds only what the list suggests, in US dollars. Every model
    left out, every configured price that differs and every long-context
    tier gets its own ``!`` line (``@AC-prices-1`` … ``@AC-prices-3``).
    """
    read = suggestions.read_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "Suggested prices from LiteLLM's community price list",
        f"({suggestions.url}, read {read}).",
        "Check them against your provider's pricing page before you paste them.",
        "",
    ]
    if suggestions.suggested:
        width = max(len(json.dumps(s.model)) for s in suggestions.suggested)
        entries = [
            f"    {json.dumps(s.model) + ':':<{width + 1}} "
            f'{{"input": {_number(s.input)}, "output": {_number(s.output)}}}'
            for s in suggestions.suggested
        ]
        lines += [
            '"prices": {',
            '  "currency": "USD",',
            '  "models": {',
            ",\n".join(entries),
            "  }",
            "}",
            "",
        ]
        if "prices" in config:
            lines.append(
                "Merge it into your prices: models and sources not listed here keep theirs."
            )
    else:
        lines.append("The list has no price for any configured model.")
    currency = config.get("prices", {}).get("currency", "USD")
    if suggestions.suggested and currency != "USD":
        lines.append(f"! Your prices are in {currency}; these are USD, not converted.")
    for s in suggestions.suggested:
        if s.long_context_above is not None:
            lines.append(
                f"! {s.model}: the list prices prompts above "
                f"{s.long_context_above}K tokens higher; this is the base rate."
            )
        if s.differs and s.configured is not None:
            lines.append(
                f"! {s.model}: you set input {_number(s.configured['input'])}, "
                f"output {_number(s.configured['output'])}; the list says "
                f"{_number(s.input)}, {_number(s.output)}."
            )
    for model, reason in suggestions.unknown.items():
        lines.append(f"! {model}: {reason}, no suggestion.")
    return "\n".join(lines) + "\n"

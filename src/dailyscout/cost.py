# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""What Daily Scout costs, from the reader's prices (ADR-0026).

Daily Scout never knows a price: providers change them without notice and
contracts differ, so a price table shipped in the package would be wrong by
the time anyone read it (ADR-0020). Prices come only from the configuration's
``prices``, per million tokens, and a model without one is named as unpriced,
never costed at zero.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any


def currency_of(config: dict[str, Any]) -> str:
    """The configured currency label, ``USD`` by default. Nothing is converted."""
    currency: str = config.get("prices", {}).get("currency", "USD")
    return currency


def model_prices(config: dict[str, Any]) -> dict[str, dict[str, float]]:
    """``{model: {"input": …, "output": …}}`` per million tokens, as configured."""
    models: dict[str, dict[str, float]] = config.get("prices", {}).get("models", {})
    return models


def configured_models(config: dict[str, Any]) -> list[str]:
    """The models the configuration will call, each once, in a fixed order.

    Scoring uses ``model_filter`` and summarising ``model_summarize``, each
    falling back to ``model``.
    """
    names: list[str] = []
    model = config.get("model")
    for name in (
        config.get("model_filter", model),
        config.get("model_summarize", model),
    ):
        if isinstance(name, str) and name and name not in names:
            names.append(name)
    return names


def unpriced_models(config: dict[str, Any]) -> list[str]:
    """The configured models that have no price."""
    priced = model_prices(config)
    return [name for name in configured_models(config) if name not in priced]


@dataclass(frozen=True)
class Cost:
    """What some usage cost at the configured prices.

    Attributes:
        currency: The configured label.
        per_model: The cost of each priced model that was used.
        unpriced: The models used that have no price, in usage order; their
            cost is unknown, never zero.
    """

    currency: str
    per_model: dict[str, float] = field(default_factory=dict)
    unpriced: list[str] = field(default_factory=list)

    @property
    def total(self) -> float:
        """The sum over priced models; it leaves the unpriced ones out."""
        return sum(self.per_model.values())


def cost_of(usage: Mapping[str, Any], config: dict[str, Any]) -> Cost:
    """Cost *usage* (``{model: ModelUsage}``) at the configured prices.

    Pure: the same usage and prices always give the same cost.
    """
    prices = model_prices(config)
    cost = Cost(currency=currency_of(config))
    for model, used in usage.items():
        price = prices.get(model)
        if price is None:
            cost.unpriced.append(model)
            continue
        cost.per_model[model] = (
            used.input_tokens * price["input"] + used.output_tokens * price["output"]
        ) / 1_000_000
    return cost


def money(amount: float, currency: str) -> str:
    """*amount* with four decimals and the currency label, e.g. ``0.0412 USD``."""
    return f"{amount:.4f} {currency}"


def cost_lines(usage: Mapping[str, Any], config: dict[str, Any]) -> list[str]:
    """The log lines stating what *usage* cost (``@AC-cost-1``, ``@AC-cost-2``).

    One line per model, priced or named as unpriced, then the total, which
    says which models it leaves out. With no prices configured at all, one
    line says the cost is not stated.
    """
    if not usage:
        return []
    if "prices" not in config:
        return ["LLM cost: not stated, because no prices are configured"]
    cost = cost_of(usage, config)
    lines = [
        f"LLM cost: {model} — "
        + (
            money(cost.per_model[model], cost.currency)
            if model in cost.per_model
            else "no price configured"
        )
        for model in usage
    ]
    if not cost.per_model:
        lines.append("Total cost: not stated, because no model used has a price")
        return lines
    total = f"Total cost: {money(cost.total, cost.currency)}"
    if cost.unpriced:
        total += f" (leaves out unpriced: {', '.join(cost.unpriced)})"
    lines.append(total)
    return lines

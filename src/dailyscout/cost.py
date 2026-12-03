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

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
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


# ---------------------------------------------------------------------------
# A period's cost: `dailyscout cost` (TASK-066)
# ---------------------------------------------------------------------------

#: The commands, in the order a period's cost lists them.
COMMANDS = ("run", "kb build", "kb ask")


def _used(entries: list[Any]) -> dict[str, Any]:
    """Sum ledger entries per model, keeping first-seen order."""
    from .llm.base import ModelUsage

    totals: dict[str, ModelUsage] = {}
    for entry in entries:
        used = totals.setdefault(entry.model, ModelUsage())
        used.calls += entry.calls
        used.input_tokens += entry.input_tokens
        used.output_tokens += entry.output_tokens
        used.calls_without_counts += entry.calls_without_counts
    return totals


def _stated(cost: Cost) -> str:
    """A cost as text, saying what it leaves out."""
    if not cost.per_model:
        return (
            "not stated, no model used has a price"
            if cost.unpriced
            else money(0, cost.currency)
        )
    text = money(cost.total, cost.currency)
    if cost.unpriced:
        text += f" (leaves out unpriced: {', '.join(cost.unpriced)})"
    return text


def render_cost(
    entries: list[Any],
    start: datetime,
    end: datetime,
    config: dict[str, Any],
    truncated_by_retention: bool = False,
) -> str:
    """A period's cost as plain text (``@AC-cost-4``). Pure.

    *entries* are the ledger's, oldest first. Every amount uses the prices in
    *config*, so a corrected price applies to past usage (``@AC-cost-5``).
    """
    currency = currency_of(config)
    lines = [
        f"Daily Scout cost: {start:%Y-%m-%d} to {end:%Y-%m-%d}",
        "",
    ]
    if truncated_by_retention:
        lines += [
            "Earlier usage was not retained, so this covers only the period still",
            "stored. Increase retention_days to keep more.",
            "",
        ]
    if not entries:
        lines.append("No usage was kept in this period.")
        return "\n".join(lines) + "\n"
    if "prices" not in config:
        lines += [
            "No prices are configured, so only tokens are shown. Set prices to see costs.",
            "",
        ]

    usage = _used(entries)
    period = cost_of(usage, config)
    lines += [f"Total: {_stated(period)}", "", "By model:"]
    for model, used in usage.items():
        amount = (
            money(period.per_model[model], currency)
            if model in period.per_model
            else "no price"
        )
        lines.append(
            f"  {model}: {used.calls:,} call(s), {used.input_tokens:,} input / "
            f"{used.output_tokens:,} output tokens — {amount}"
        )
    lines += ["", "By command:"]
    commands = [c for c in COMMANDS if any(e.command == c for e in entries)]
    commands += sorted({e.command for e in entries} - set(COMMANDS))
    for command in commands:
        spent = cost_of(_used([e for e in entries if e.command == command]), config)
        lines.append(f"  {command}: {_stated(spent)}")

    if period.per_model:
        first = entries[0].recorded_at
        days = max(1, math.ceil((end - first).total_seconds() / 86400))
        daily = period.total / days
        lines += [
            "",
            f"Average per day: {money(daily, currency)} over {days} day(s).",
            f"A 30-day month at that average: {money(daily * 30, currency)}.",
        ]
    return "\n".join(lines) + "\n"


def period_cost(
    config: dict[str, Any], since: timedelta, now: datetime | None = None
) -> str:
    """Read the ledger for the window ending *now* and render its cost.

    The window is clamped to ``retention_days`` and says so, as a report
    does (``@AC-report-9``).

    Raises:
        StoreError: If the store cannot be opened or read.
        NotImplementedError: If the store keeps no usage.
    """
    from .plugins import create_store

    end = now or datetime.now(timezone.utc)
    requested = end - since
    retention_start = end - timedelta(days=config.get("retention_days", 365))
    truncated = requested < retention_start
    start = retention_start if truncated else requested
    store = create_store(config)
    store.open(config)
    try:
        entries = store.usage_between(start, end)
    finally:
        store.close()
    return render_cost(entries, start, end, config, truncated)

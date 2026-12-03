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

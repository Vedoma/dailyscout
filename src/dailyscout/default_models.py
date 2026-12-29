# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The model each built-in provider uses when the configuration names none.

One place, because providers retire models: when one goes, its line here is the
change to make, with ``config.example.json`` and the documentation, which
``tests/test_default_models.py`` holds to the same names.
"""

#: Each provider's newest general model in its middle price tier, 2026-12-29.
DEFAULT_MODELS: dict[str, str] = {
    "claude": "claude-sonnet-5-6",
    "openai": "gpt-6.2-sol",
    "gemini": "gemini-3.8-flash",
    # LiteLLM reaches any provider; this is the same model as Claude's default.
    "litellm": "anthropic/claude-sonnet-5-6",
}

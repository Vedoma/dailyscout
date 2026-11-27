# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The living spec must describe the code that actually runs.

Every fold of a change into docs/spec/ has left at least one claim behind that
the code no longer satisfied - a defaults table listing 8 of 11 keys, a CLI
said to have two commands, an alias never documented. Each was found by
comparing the spec with the running code, never by re-reading the spec. These
tests make that comparison a build failure instead of a habit.

They check facts the code can state about itself - configuration keys,
commands, profile fields - not prose. A spec can still be wrong in ways this
cannot see; it can no longer be wrong in these.
"""

import pathlib
import re

import pytest

from src.dailyscout.cli import cli
from src.dailyscout.config import _DEFAULT_CONFIG
from src.dailyscout.config_schema import PROFILE_FIELDS, SCHEMA
from src.dailyscout.llm._shared import FILTER_SYSTEM
from src.dailyscout.plugins import (
    DELIVERY_REGISTRY,
    LLM_REGISTRY,
    SOURCE_REGISTRY,
    STORE_REGISTRY,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = (ROOT / "docs/spec/technical-spec.md").read_text()
CONTRACTS = (ROOT / "docs/spec/api-contracts.md").read_text()

NUMBER_WORDS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven"}


def test_defaults_table_lists_exactly_the_default_keys():
    """§2.2 calls its table 'the complete set'; it listed 8 of 11 for two folds."""
    start = SPEC.index("`_DEFAULT_CONFIG` (the complete set):")
    table = SPEC[start : SPEC.index("\n\n", SPEC.index("|---|", start))]
    listed = set(re.findall(r"^\| `(\w+)` \|", table, re.M))
    assert listed == set(_DEFAULT_CONFIG), (
        f"missing from §2.2: {sorted(set(_DEFAULT_CONFIG) - listed)}; "
        f"listed but not defaults: {sorted(listed - set(_DEFAULT_CONFIG))}"
    )


def _contract_config_table() -> set[str]:
    """Keys documented as rows of the api-contracts §2 table.

    Deliberately the table, not the whole file: a key mentioned only in the
    revision history is not documented, and matching anywhere let a renamed
    table row pass unnoticed.
    """
    start = CONTRACTS.index("## 2. Configuration Schema")
    section = CONTRACTS[start : CONTRACTS.index("\n## 3", start)]
    return set(re.findall(r"^\| `(\w+)` \|", section, re.M))


def test_contract_table_documents_exactly_the_schema_keys():
    documented = _contract_config_table()
    assert documented == set(SCHEMA), (
        f"undocumented: {sorted(set(SCHEMA) - documented)}; "
        f"documented but not in the schema: {sorted(documented - set(SCHEMA))}"
    )


@pytest.mark.parametrize("field", sorted(PROFILE_FIELDS))
def test_every_profile_field_is_in_the_contract(field):
    assert f"`{field}`" in CONTRACTS, (
        f"api-contracts.md does not document profile.{field}"
    )


@pytest.mark.parametrize("command", sorted(cli.commands))
def test_every_command_is_in_the_spec(command):
    """`validate` shipped in #162 and was never folded in until an audit caught it."""
    assert f"**`{command}`**" in SPEC, (
        f"technical-spec §2.1 does not document `{command}`"
    )


def test_command_count_is_right():
    match = re.search(r"Group `dailyscout` with (\w+) commands", SPEC)
    assert match, "technical-spec §2.1 no longer states a command count"
    assert match.group(1) == NUMBER_WORDS[len(cli.commands)], (
        f"§2.1 says {match.group(1)}; the CLI has {len(cli.commands)}"
    )


@pytest.mark.parametrize(
    "registry",
    [LLM_REGISTRY, DELIVERY_REGISTRY, SOURCE_REGISTRY, STORE_REGISTRY],
    ids=["llm", "delivery", "sources", "stores"],
)
def test_every_built_in_adapter_name_appears_in_the_spec(registry):
    text = SPEC + CONTRACTS
    for name in registry._lazy:
        # Documented either as a bare name or as a quoted default value.
        assert f"`{name}`" in text or f'"{name}"' in text, (
            f"built-in adapter `{name}` is undocumented"
        )


@pytest.mark.parametrize(
    "claim",
    [
        "no persistence",
        "per-invocation only",
        "does *not* exist",
        "Never rendered in any delivery payload",
    ],
)
def test_claims_falsified_by_earlier_milestones_stay_gone(claim):
    assert claim not in SPEC + CONTRACTS


def test_the_spec_and_the_default_prompt_agree_on_neutrality():
    assert "no country, region or industry" in SPEC
    for term in ("Polish", "Europe", "US-only"):
        assert term not in FILTER_SYSTEM

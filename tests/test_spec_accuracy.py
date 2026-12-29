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
from src.dailyscout.delivery.base import DeliveryAdapter
from src.dailyscout.llm._shared import FILTER_SYSTEM
from src.dailyscout.llm.base import LLMAdapter
from src.dailyscout.plugins import (
    DELIVERY_REGISTRY,
    LLM_REGISTRY,
    SOURCE_REGISTRY,
    STORE_REGISTRY,
)
from src.dailyscout.sources.base import SourceAdapter
from src.dailyscout.store.base import ArticleStore

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = (ROOT / "docs/spec/technical-spec.md").read_text()
CONTRACTS = (ROOT / "docs/spec/api-contracts.md").read_text()
DATA_MODEL = (ROOT / "docs/spec/data-model.md").read_text()

NUMBER_WORDS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}


def test_defaults_table_lists_exactly_the_default_keys():
    """§2.2 calls its table 'the complete set'; it listed 8 of 11 for two folds."""
    start = SPEC.index("`_DEFAULT_CONFIG` (the complete set):")
    table = SPEC[start : SPEC.index("\n\n", SPEC.index("|---|", start))]
    listed = set(re.findall(r"^\| `(\w+)` \|", table, re.M))
    assert listed == set(_DEFAULT_CONFIG), (
        f"missing from §2.2: {sorted(set(_DEFAULT_CONFIG) - listed)}; "
        f"listed but not defaults: {sorted(listed - set(_DEFAULT_CONFIG))}"
    )


def test_bundled_feed_counts_match_the_feed_file():
    """#229: the spec quoted 25 feeds for a file whose seven dead ones nobody noticed."""
    import json

    feeds = json.loads((ROOT / "src/dailyscout/feeds/default.json").read_text())
    per_region = ", ".join(
        f"`{region}` ({len(entries)})" for region, entries in feeds.items()
    )
    total = sum(len(entries) for entries in feeds.values())
    assert f"{per_region}\n= {total} feeds." in SPEC
    assert f"{total} public RSS feeds" in SPEC
    assert f"the {total} bundled feeds" in SPEC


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
        # Falsified by fixes rather than milestones, and missed for that reason:
        # a fix PR changed the code and nothing asked it to change the spec.
        "no state of any kind",  # the article store (CHANGE-0002)
        "No validation, no schema file",  # config validation (#66)
        "raises `KeyError`",  # MissingCredentialError (#63)
        "declares `0.1.0`",  # single-sourced version (#134)
        "**without escaping**",  # email HTML escaped (#135)
        "passes no SSL context",  # verified STARTTLS (#179)
        "Exit codes are only",  # Click exits 2 on a usage error
        "three abstract base classes",  # ArticleStore is the fourth
        "the defaults are used silently",  # a named missing config fails (#188)
        "silently yields the defaults",  # same claim in technical-spec §2.1
        "unhandled `StoreError`",  # an unrecorded delivery is reported (#190)
        "`FileNotFoundError` for a configured",  # feed_path checked at load (#190)
        "is not handled: it surfaces as a",  # report handles both cases (#190)
        "only if the schema passes",  # check reports everything in one run (#189)
        "silently dropped from the rendered body",  # rendered under Other (#196)
        "any other category is dropped",  # same claim in api-contracts §4
        "anything else is dropped from the body",  # same claim in data-model
        "the digest drops them",  # technical-spec §2.7 cited the old behaviour
        "SMTP has no implicit-TLS path",  # SMTP_SSL on port 465 (#198)
        "STARTTLS only",  # same claim in the technology table
        "injects secrets no test consumes",  # e2e job removed (#200)
        "The Slack footer is hard-coded",  # credits Daily Scout (#202)
        "**Prompts omit article URLs**, so",  # accepted limitation, §2.4 (#210)
        "Which of the remaining items are accepted",  # §9 has no open items (#210)
        "is the only source implementation shipped",  # hackernews ships (CHANGE-0005)
        "one source serves a",  # a source list is combined (CHANGE-0006)
        "Summaries can therefore only restate",  # article text (CHANGE-0007)
        "No interface here is versioned or guaranteed",  # ADR-0018 (#248)
        "Teams `[title](link)`",  # Teams links via Action.OpenUrl (#252)
        "No prompt-injection mitigation exists",  # ADR-0019
        "No performance target has ever been specified or measured",  # ADR-0020
        "is enforced\nnowhere at runtime",  # ADR-0019 validates answers (ADR-0022)
        "file written by a different version is",  # v1 migrates (ADR-0023)
        "No migration path exists yet",  # same claim in data-model §6
        "Group `dailyscout` with five commands",  # kb (CHANGE-0008)
        "There is no daemon,\nscheduler or server",  # kb serve (CHANGE-0009)
        "a group whose one subcommand",  # kb ask, kb serve (CHANGE-0009)
        "built they are read by nothing",  # run reads the schedule (CHANGE-0010)
        "The pipeline does not use it yet",  # same, §2.6 (CHANGE-0010)
        "last delivery. Nothing reads them yet",  # same, §4.3 (CHANGE-0010)
        "Tokens are not converted to\nmoney",  # cost lines (CHANGE-0011)
        "call. It writes nothing. `search`",  # kb ask keeps usage (CHANGE-0011)
        "until the cost of a run is reported",  # cost lines exist (CHANGE-0011)
        "In memory only — never stored",  # text is kept (CHANGE-0012)
        "Retention defaults to **90 days**",  # 365 (CHANGE-0012)
        "Until videos are watched, nothing else reads them",  # run does (CHANGE-0012)
        "Two source implementations ship",  # x (CHANGE-0013)
        "Sole implementation: `RSSSource`",  # three sources (CHANGE-0013)
        "with eight commands, one of them an alias and one a group",  # prices (CHANGE-0014)
        "Group `dailyscout` with nine commands",  # impact (CHANGE-0018)
        '| `model` | `"claude-sonnet-4-20250514"` |',  # retired (#616)
        "The Claude adapter allows 4000 output tokens",  # 16,000 (#617)
        "no run\ncalls it yet",  # digests are briefings (CHANGE-0018)
        "Recorded impacts are not yet shown in a digest",  # they are (CHANGE-0018)
        "**No price is bundled or fetched.**",  # prices suggest (CHANGE-0014)
        "exit 1; on YouTube the message suggests",  # exact host match (#439)
        "reads no credential variable itself (it only defaults",  # LITELLM_LOG (#454)
        "| HTTP | requests `>=2.31` |",  # floor raised (#458)
        "the Docker image runs as root",  # unprivileged image (#482)
        "*Daily Tech & Business Digest* and the date",  # Daily Scout heading (CHANGE-0015)
        "(`\"🤖 Curated by Daily Scout\"`), not a model",  # Slack footer (CHANGE-0015)
        "names a delivery's period, for example",  # period_title wording (CHANGE-0015)
    ],
)
def test_claims_falsified_by_earlier_milestones_stay_gone(claim):
    assert claim not in SPEC + CONTRACTS + DATA_MODEL


def test_the_spec_and_the_default_prompt_agree_on_neutrality():
    assert "no country, region or industry" in SPEC
    for term in ("Polish", "Europe", "US-only"):
        assert term not in FILTER_SYSTEM


# ---------------------------------------------------------------------------
# The extension contract: what a third party can subclass and register.
# ---------------------------------------------------------------------------

EXTENSION_BASES = [SourceAdapter, LLMAdapter, DeliveryAdapter, ArticleStore]


@pytest.mark.parametrize("base", EXTENSION_BASES, ids=lambda b: b.__name__)
def test_every_abstract_method_is_in_the_contract(base):
    """api-contracts §3 omitted ArticleStore entirely for two milestones."""
    for method in sorted(base.__abstractmethods__):
        assert f"def {method}(" in CONTRACTS, (
            f"{base.__name__}.{method} is undocumented"
        )


@pytest.mark.parametrize(
    "method",
    [
        "kb_pending",
        "kb_pending_count",
        "kb_record_build",
        "kb_snapshot",
        "kb_article_texts",
    ],
)
def test_the_knowledge_base_store_methods_are_in_the_contract(method):
    """Not abstract, so the test above cannot see them (ADR-0023, ADR-0024)."""
    assert hasattr(ArticleStore, method)
    assert f"def {method}(" in CONTRACTS


@pytest.mark.parametrize("method", ["extract_mentions", "answer_question"])
def test_the_knowledge_base_llm_methods_are_in_the_contract(method):
    """Not abstract either (ADR-0023, ADR-0024)."""
    assert hasattr(LLMAdapter, method)
    assert method not in LLMAdapter.__abstractmethods__
    assert f"def {method}(" in CONTRACTS


@pytest.mark.parametrize(
    "registry",
    [LLM_REGISTRY, DELIVERY_REGISTRY, SOURCE_REGISTRY, STORE_REGISTRY],
    ids=lambda r: r._kind,
)
def test_every_entry_point_group_is_in_the_contract(registry):
    """A group a third party cannot find is a group it cannot use."""
    assert f"`{registry._entry_point_group}`" in CONTRACTS


# ---------------------------------------------------------------------------
# Cross-references: §9 renumbers as items resolve, and references rot with it.
# ---------------------------------------------------------------------------


def _open_items() -> int:
    """How many entries §9's open list currently has."""
    start = SPEC.index("## 9. Open Technical Questions")
    section = SPEC[
        start : SPEC.index("\n| ", start)
    ]  # the open list precedes the resolved table
    return len(re.findall(r"^\d+\. ", section, re.M))


def _live_text(document: str) -> str:
    """The document without its revision history, which may cite old numbering."""
    marker = re.search(r"^## \d+\. Revision History", document, re.M)
    return document[: marker.start()] if marker else document


DOCUMENTS = {
    "technical-spec": SPEC,
    "api-contracts": CONTRACTS,
    "data-model": DATA_MODEL,
}


@pytest.mark.parametrize("name", DOCUMENTS)
def test_section_9_references_point_at_an_open_item(name):
    """Five of these pointed at items that had been resolved and renumbered away."""
    count = _open_items()
    for number in re.findall(r"§9\.(\d+)", _live_text(DOCUMENTS[name])):
        assert 1 <= int(number) <= count, (
            f"{name} cites §9.{number}; §9 has {count} items"
        )


def test_technical_spec_section_references_resolve():
    """A bare §N.M in the technical spec must name one of its own headings.

    References into api-contracts.md are written with the file name in front,
    which is how they are told apart.
    """
    headings = set(re.findall(r"^#{2,3} (\d+(?:\.\d+)?)[. ]", SPEC, re.M))
    text = _live_text(SPEC)
    for match in re.finditer(r"§(\d+\.\d+)", text):
        section = match.group(1)
        if section.startswith("9."):
            continue  # list items, checked above
        if "api-contracts" in text[max(0, match.start() - 25) : match.start()]:
            continue
        assert section in headings, (
            f"technical-spec cites §{section}, which has no heading"
        )

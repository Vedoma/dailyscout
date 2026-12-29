# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Declarative schema and validation for Daily Scout configuration.

Implements TASK-006.  The configuration was previously a shallow dict merge
with no validation at all: unknown keys, wrong types and out-of-range values
were accepted silently, and a bad value surfaced — if at all — as a confusing
failure much later, after network calls had already been made.

Deliberately stdlib-only.  Issue #66 proposed Pydantic, which would model this
more tersely, but adding a runtime dependency is an ADR-bar technology
choice; it is not something to decide while implementing a validation task.  The schema below is a plain table, so
swapping in a library later is a contained change.

Validation **collects every problem** rather than raising on the first, because
a user fixing a config one error per run is a poor experience.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Field:
    """One configuration key's contract."""

    types: tuple[type, ...]
    required: bool = False
    minimum: float | None = None
    maximum: float | None = None
    choices: tuple[str, ...] | None = field(default=None)
    note: str = ""

    def describe(self) -> str:
        names = " or ".join(t.__name__ for t in self.types)
        if self.choices:
            return f"{names} (one of: {', '.join(self.choices)})"
        if self.minimum is not None and self.maximum is not None:
            return f"{names} between {self.minimum} and {self.maximum}"
        if self.minimum is not None:
            return f"{names} >= {self.minimum}"
        return names


#: The values of ``delivery_schedule`` (ADR-0025); ``once-daily`` is ADR-0035's.
SCHEDULES = ("daily", "once-daily", "weekly", "monthly")

#: The values of ``kb_scope`` (ADR-0031).
KB_SCOPES = ("delivered", "kept")

#: The values of ``delivery_weekday``, Monday first as in :mod:`datetime`.
WEEKDAYS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)


# The documented contract, mirroring docs/spec/api-contracts.md §2.
# Adapter names are NOT constrained here: the registry owns that vocabulary, and
# a third-party adapter may legitimately register a name this table cannot know.
SCHEMA: dict[str, Field] = {
    "top_n_stories": Field((int,), minimum=1),
    "hours_back": Field((int,), minimum=1),
    "min_relevance_score": Field((int,), minimum=0, maximum=10),
    "batch_size": Field((int,), minimum=1),
    "entries_per_feed": Field((int,), minimum=1),
    "retry_max_attempts": Field((int,), minimum=1),
    "batch_sleep_seconds": Field((int, float), minimum=0),
    "source": Field(
        (str, list),
        note="one name, or a list of names (ADR-0015); see validate_source",
    ),
    "llm_provider": Field((str,), note="resolved by the LLM registry"),
    "delivery_platform": Field((str,), note="resolved by the delivery registry"),
    "model": Field((str,)),
    "model_filter": Field((str,)),
    "model_summarize": Field((str,)),
    "feed_path": Field((str,)),
    # Bundled feed collections (ADR-0033), read by the rss source.
    "feed_collections": Field((list,), note="names; see validate_feed_collections"),
    # Hacker News selection (ADR-0014); inert unless source is "hackernews".
    # 1000 is the search API's page limit.
    "hn_min_points": Field((int,), minimum=0),
    "hn_max_stories": Field((int,), minimum=1, maximum=1000),
    # Article text for summaries (ADR-0017); the extra it needs is checked by
    # article_text.missing_extra, not here, since the schema knows no imports.
    "fetch_article_text": Field((bool,)),
    "article_text_max_chars": Field((int,), minimum=500, maximum=20000),
    "user_context": Field((dict,)),
    "store": Field((str,), note="resolved by the store registry"),
    "store_path": Field((str,)),
    "retention_days": Field((int,), minimum=1),
    "profile": Field((dict,), note="validated field by field; see PROFILE_FIELDS"),
    # What the reader has at stake (ADR-0034). A path is replaced by the list in
    # that file when the configuration loads.
    "stakes": Field((list, str), note="validated field by field; see validate_stakes"),
    "impact_max_per_run": Field((int,), minimum=1),
    # What may interrupt the reader, and where (ADR-0035); inert without stakes.
    "alerts": Field((dict,), note="validated field by field; see validate_alerts"),
    # Whether an empty digest is replaced by a note of what was checked (ADR-0036).
    "quiet_note": Field((bool,)),
    # The knowledge base (ADR-0023); read only by `dailyscout kb build`.
    "kb_path": Field(
        (str,), note="unset: beside the store file; see kb.resolve_kb_path"
    ),
    "kb_min_mentions": Field((int,), minimum=1),
    "kb_max_articles_per_build": Field((int,), minimum=1),
    # What the knowledge base learns from (ADR-0031): the digest, or every
    # relevant article a run scored.
    "kb_scope": Field((str,), choices=KB_SCOPES),
    # Asking the knowledge base (ADR-0024); read only by `kb ask` and `kb serve`.
    "kb_ask_max_articles": Field((int,), minimum=1),
    # One small call plans the search before asking (ADR-0032).
    "kb_ask_plan": Field((bool,)),
    # Scheduled delivery (ADR-0025). Read by `run`; inert while daily.
    "delivery_schedule": Field((str,), choices=SCHEDULES),
    "delivery_weekday": Field((str,), choices=WEEKDAYS),
    # 28 at most, so that every month has the day.
    "delivery_day": Field((int,), minimum=1, maximum=28),
    # The hour, in UTC, of a once-daily delivery (ADR-0035).
    "delivery_hour": Field((int,), minimum=0, maximum=23),
    "collect_max_per_run": Field((int,), minimum=1),
    # YouTube video analysis (ADR-0027); off by default, and no model is
    # assumed, because model names change faster than releases.
    "youtube_video_analysis": Field((bool,)),
    "youtube_video_model": Field(
        (str,), note="a Gemini model; required with analysis on"
    ),
    "youtube_max_videos_per_run": Field((int,), minimum=1),
    # X (ADR-0028); read only by the x source.
    "x": Field((dict,), note="validated field by field; see validate_x"),
    # Research papers (ADR-0030); read only by the papers source.
    "papers": Field((dict,), note="validated field by field; see validate_papers"),
    # The reader's prices (ADR-0026); nothing is bundled or fetched.
    "prices": Field((dict,), note="validated field by field; see validate_prices"),
}

# The reader profile (ADR-0013). Unlike top-level keys, an unknown field here is
# an *error*: a misspelt `intrests` would otherwise be silently ignored, and the
# reader would get general-interest scoring while believing they had described
# themselves.
PROFILE_FIELDS: dict[str, type] = {
    "role": str,
    "sector": str,
    "region": str,
    "interests": list,
    "ignore": list,
    "watch": list,
}


def validate_profile(profile: dict[str, Any]) -> list[str]:
    """Return one problem per invalid field in a reader profile.

    Problems name the field in dotted form, such as ``profile.watch``, so they
    read unambiguously alongside top-level problems.
    """
    problems: list[str] = []
    for key, value in sorted(profile.items()):
        expected = PROFILE_FIELDS.get(key)
        if expected is None:
            problems.append(
                f"profile.{key}: unknown field. Expected one of: "
                + ", ".join(sorted(PROFILE_FIELDS))
            )
            continue
        if expected is str:
            if not isinstance(value, str):
                problems.append(
                    f"profile.{key}: expected a string, got {type(value).__name__}"
                )
            continue
        if not isinstance(value, list):
            problems.append(
                f"profile.{key}: expected a list of strings, got {type(value).__name__}"
            )
            continue
        for index, item in enumerate(value):
            if not isinstance(item, str) or not item.strip():
                problems.append(
                    f"profile.{key}[{index}]: expected a non-empty string, got {item!r}"
                )
    return problems


#: Most stakes a configuration may declare (ADR-0034).
MAX_STAKES = 10

#: The text fields of a stake, all required, with their longest length.
STAKE_TEXTS = {"name": 60, "about": 300}

#: The list fields of a stake: at most STAKE_LIST_ITEMS of STAKE_ITEM_CHARS each.
STAKE_LISTS = ("depends_on", "changes_if")
STAKE_LIST_ITEMS = 10
STAKE_ITEM_CHARS = 80

STAKE_FIELDS = (*STAKE_TEXTS, *STAKE_LISTS, "until")


def validate_stakes(stakes: list[Any]) -> list[str]:
    """Return one problem per invalid field in ``stakes`` (ADR-0034).

    Each names the stake, by position and by name when it has one, and the
    field. None repeats what a field holds: the text describes private plans,
    and the output of ``check`` is meant to be safe to paste into an issue.
    """
    problems: list[str] = []
    if len(stakes) > MAX_STAKES:
        problems.append(f"stakes: at most {MAX_STAKES}, got {len(stakes)}")
    seen: dict[str, str] = {}
    for index, stake in enumerate(stakes):
        label = f"stakes[{index}]"
        if not isinstance(stake, dict):
            problems.append(f"{label}: expected an object, got {type(stake).__name__}")
            continue
        name = stake.get("name")
        if isinstance(name, str) and name.strip():
            name = " ".join(name.split())
            if len(name) <= STAKE_TEXTS["name"]:
                label = f"{label} ({name})"
            if name.casefold() in seen:
                problems.append(
                    f"{label}.name: already used by {seen[name.casefold()]}; "
                    "each stake needs its own name"
                )
            seen.setdefault(name.casefold(), f"stakes[{index}]")
        for key in sorted(set(stake) - set(STAKE_FIELDS)):
            problems.append(
                f"{label}.{key}: unknown field. Expected one of: "
                + ", ".join(STAKE_FIELDS)
            )
        for key, longest in STAKE_TEXTS.items():
            if key not in stake:
                problems.append(f"{label}.{key}: required but missing")
            else:
                problems.extend(_text_problems(f"{label}.{key}", stake[key], longest))
        for key in STAKE_LISTS:
            if key in stake:
                problems.extend(_stake_list_problems(f"{label}.{key}", stake[key]))
        if "until" in stake and not _is_iso_date(stake["until"]):
            problems.append(f"{label}.until: expected a date such as 2027-06-30")
    return problems


#: The fields of ``alerts`` (ADR-0035).
ALERT_FIELDS = ("max_per_day", "delivery_platform")

#: Most impacts a configuration may let interrupt the reader in 24 hours.
MAX_ALERTS_PER_DAY = 20


def validate_alerts(alerts: dict[str, Any]) -> list[str]:
    """Return one problem per invalid field in ``alerts`` (ADR-0035).

    An unknown field is an error, as in ``profile``: a misspelt limit would
    otherwise interrupt the reader more often than they asked.
    """
    problems = [
        f"alerts.{key}: unknown field. Expected one of: " + ", ".join(ALERT_FIELDS)
        for key in sorted(set(alerts) - set(ALERT_FIELDS))
    ]
    limit = alerts.get("max_per_day", 0)
    if isinstance(limit, bool) or not isinstance(limit, int):
        problems.append(f"alerts.max_per_day: expected int, got {type(limit).__name__}")
    elif not 0 <= limit <= MAX_ALERTS_PER_DAY:
        problems.append(
            f"alerts.max_per_day: must be between 0 and {MAX_ALERTS_PER_DAY}, "
            f"got {limit}"
        )
    platform = alerts.get("delivery_platform", "slack")
    if not isinstance(platform, str):
        problems.append(
            "alerts.delivery_platform: expected a string, "
            f"got {type(platform).__name__}"
        )
    elif not platform.strip():
        problems.append("alerts.delivery_platform: must not be empty")
    return problems


def _text_problems(label: str, value: Any, longest: int) -> list[str]:
    if not isinstance(value, str):
        return [f"{label}: expected a string, got {type(value).__name__}"]
    if not value.strip():
        return [f"{label}: must not be empty"]
    if len(value) > longest:
        return [f"{label}: at most {longest} characters, got {len(value)}"]
    return []


def _stake_list_problems(label: str, value: Any) -> list[str]:
    if not isinstance(value, list):
        return [f"{label}: expected a list of strings, got {type(value).__name__}"]
    problems = []
    if len(value) > STAKE_LIST_ITEMS:
        problems.append(f"{label}: at most {STAKE_LIST_ITEMS} items, got {len(value)}")
    for index, item in enumerate(value):
        problems.extend(_text_problems(f"{label}[{index}]", item, STAKE_ITEM_CHARS))
    return problems


def _is_iso_date(value: Any) -> bool:
    # The pattern first: fromisoformat also takes forms such as 2027-W26-3.
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


#: The fields of ``prices`` (ADR-0026); ``sources`` prices paid sources (ADR-0028).
PRICE_FIELDS = ("currency", "models", "sources")

#: The fields of one model's price, per million tokens.
MODEL_PRICE_FIELDS = ("input", "output")


def validate_prices(prices: dict[str, Any]) -> list[str]:
    """Return one problem per invalid entry in ``prices`` (ADR-0026).

    ``currency`` is a three-letter label; ``models`` maps each model name to a
    non-negative ``input`` and ``output`` price per million tokens. An unknown
    field is an error, as in ``profile``: a misspelt ``modles`` would leave
    every run unpriced without saying why.
    """
    problems: list[str] = []
    for key in sorted(prices):
        if key not in PRICE_FIELDS:
            problems.append(
                f"prices.{key}: unknown field. Expected one of: "
                + ", ".join(PRICE_FIELDS)
            )
    currency = prices.get("currency", "USD")
    if not (
        isinstance(currency, str)
        and len(currency) == 3
        and currency.isascii()
        and currency.isalpha()
    ):
        problems.append(
            f"prices.currency: expected three letters such as USD, got {currency!r}"
        )
    models = prices.get("models", {})
    if not isinstance(models, dict):
        problems.append(
            f"prices.models: expected an object, got {type(models).__name__}"
        )
        return problems
    for name, price in sorted(models.items()):
        label = f"prices.models.{name}"
        if not name.strip():
            problems.append("prices.models: a model name must not be empty")
            continue
        if not isinstance(price, dict):
            problems.append(
                f"{label}: expected an object with input and output, "
                f"got {type(price).__name__}"
            )
            continue
        for field_name in sorted(set(price) - set(MODEL_PRICE_FIELDS)):
            problems.append(
                f"{label}.{field_name}: unknown field. Expected input and output"
            )
        for field_name in MODEL_PRICE_FIELDS:
            value = price.get(field_name)
            if value is None:
                problems.append(f"{label}.{field_name}: required but missing")
            elif isinstance(value, bool) or not isinstance(value, (int, float)):
                problems.append(
                    f"{label}.{field_name}: expected a number, got {value!r}"
                )
            elif value < 0:
                problems.append(f"{label}.{field_name}: must be >= 0, got {value}")
    problems.extend(_validate_source_prices(prices.get("sources", {})))
    return problems


def _validate_source_prices(sources: Any) -> list[str]:
    """``prices.sources``: ``{source: {unit: price}}``, every price >= 0 (ADR-0028)."""
    if not isinstance(sources, dict):
        return [f"prices.sources: expected an object, got {type(sources).__name__}"]
    problems: list[str] = []
    for name, units in sorted(sources.items()):
        if not isinstance(units, dict):
            problems.append(
                f"prices.sources.{name}: expected an object of unit prices, "
                f"got {type(units).__name__}"
            )
            continue
        for unit, value in sorted(units.items()):
            label = f"prices.sources.{name}.{unit}"
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                problems.append(f"{label}: expected a number, got {value!r}")
            elif value < 0:
                problems.append(f"{label}: must be >= 0, got {value}")
    return problems


#: The fields of ``x`` (ADR-0028), with the types each takes.
X_FIELDS: dict[str, tuple[type, ...]] = {
    "accounts": (list,),
    "include_replies": (bool,),
    "include_reposts": (bool,),
    "max_posts_per_run": (int,),
    "monthly_budget": (int, float),
}


def validate_x(x: dict[str, Any]) -> list[str]:
    """Return one problem per invalid entry in ``x`` (ADR-0028).

    Accounts carry their id, so a run never pays to look a handle up; an
    unknown field is an error, as in ``profile``.
    """
    problems: list[str] = []
    for key, value in sorted(x.items()):
        types = X_FIELDS.get(key)
        if types is None:
            problems.append(
                f"x.{key}: unknown field. Expected one of: " + ", ".join(X_FIELDS)
            )
            continue
        if (isinstance(value, bool) and bool not in types) or not isinstance(
            value, types
        ):
            problems.append(
                f"x.{key}: expected {' or '.join(t.__name__ for t in types)}, "
                f"got {type(value).__name__}"
            )
            continue
        if key == "max_posts_per_run" and isinstance(value, int) and value < 1:
            problems.append(f"x.max_posts_per_run: must be >= 1, got {value}")
        if key == "monthly_budget" and isinstance(value, (int, float)) and value < 0:
            problems.append(f"x.monthly_budget: must be >= 0, got {value}")
    for index, account in enumerate(x.get("accounts") or []):
        label = f"x.accounts[{index}]"
        if not isinstance(account, dict):
            problems.append(f"{label}: expected an object with username and id")
            continue
        for field_name in sorted(set(account) - {"username", "id"}):
            problems.append(f"{label}.{field_name}: unknown field")
        username, account_id = account.get("username"), account.get("id")
        if not isinstance(username, str) or not username.strip():
            problems.append(f"{label}.username: expected a non-empty string")
        if not isinstance(account_id, str) or not account_id.isdigit():
            problems.append(
                f"{label}.id: expected the account's numeric id as a string; "
                "dailyscout discover https://x.com/<handle> finds it"
            )
    return problems


#: The fields of ``papers`` (ADR-0030), with the types each takes.
PAPERS_FIELDS: dict[str, tuple[type, ...]] = {
    "disciplines": (list,),
    "max_per_run": (int,),
    "contact_email": (str,),
}


def validate_papers(papers: dict[str, Any]) -> list[str]:
    """Return one problem per invalid entry in ``papers`` (ADR-0030).

    A discipline must be one Daily Scout ships; an unknown one is named with
    the valid ids. An unknown field is an error, as in ``x``.
    """
    from .sources.papers_catalog import load_disciplines

    problems: list[str] = []
    for key, value in sorted(papers.items()):
        types = PAPERS_FIELDS.get(key)
        if types is None:
            problems.append(
                f"papers.{key}: unknown field. Expected one of: "
                + ", ".join(PAPERS_FIELDS)
            )
            continue
        if isinstance(value, bool) or not isinstance(value, types):
            problems.append(
                f"papers.{key}: expected {types[0].__name__}, "
                f"got {type(value).__name__}"
            )
            continue
        if key == "max_per_run" and isinstance(value, int) and value < 1:
            problems.append(f"papers.max_per_run: must be >= 1, got {value}")
        if key == "contact_email" and isinstance(value, str) and "@" not in value:
            problems.append("papers.contact_email: expected an email address")
    known = load_disciplines()
    disciplines = papers.get("disciplines")
    for index, discipline in enumerate(
        disciplines if isinstance(disciplines, list) else []
    ):
        if isinstance(discipline, str) and discipline in known:
            continue
        problems.append(
            f"papers.disciplines[{index}]: unknown discipline {discipline!r}. "
            "Expected one of: " + ", ".join(known)
        )
    return problems


def validate_feed_collections(names: list[Any]) -> list[str]:
    """Each name a collection Daily Scout ships, once; at least one (ADR-0033)."""
    from .config import feed_collection_names

    known = feed_collection_names()
    if not names:
        return [
            "feed_collections: name at least one collection, or leave it out. "
            "Collections: " + ", ".join(known)
        ]
    problems: list[str] = []
    seen: set[str] = set()
    for name in names:
        if not isinstance(name, str) or name not in known:
            problems.append(
                f"feed_collections: unknown collection {name!r}. "
                "Collections: " + ", ".join(known)
            )
        elif name in seen:
            problems.append(f"feed_collections: {name!r} is listed twice")
        else:
            seen.add(name)
    return problems


def _names_source(config: dict[str, Any], name: str) -> bool:
    names = config.get("source", "rss")
    return name in names if isinstance(names, list) else bool(name == names)


def validate_source(source: list[Any]) -> list[str]:
    """Return one problem per invalid entry in a list of source names (ADR-0015).

    A list must be non-empty, and each entry a distinct non-empty string.
    Problems name the entry by index, such as ``source[1]``. Whether each name
    is registered is the registry's to say, not the schema's.
    """
    if not source:
        return ["source: an empty list names no source; give at least one"]
    problems: list[str] = []
    seen: set[str] = set()
    for index, name in enumerate(source):
        if not isinstance(name, str) or not name.strip():
            problems.append(
                f"source[{index}]: expected a non-empty string, got {name!r}"
            )
        elif name in seen:
            problems.append(f"source[{index}]: {name!r} is listed more than once")
        else:
            seen.add(name)
    return problems


def strip_documentation_keys(config: dict[str, Any]) -> dict[str, Any]:
    """Drop ``_``-prefixed keys used for annotation in ``config.example.json``.

    They previously flowed through the merge into the live configuration
    (a defect technical-spec §9 records as resolved).  Harmless in practice, but they made the runtime
    config differ from the documented contract for no reason.
    """
    return {k: v for k, v in config.items() if not k.startswith("_")}


def validate(config: dict[str, Any]) -> list[str]:
    """Return a human-readable problem for each invalid entry.

    An empty list means the configuration satisfies the documented contract.
    Every problem names its key, so the user can fix them all in one pass.
    """
    problems: list[str] = []

    for key, value in sorted(config.items()):
        spec = SCHEMA.get(key)
        if spec is None:
            # A warning, not an error: an unknown key is most often a typo, but
            # failing outright would break a config written for a newer version
            # or carrying a third-party adapter's own settings.
            logger.warning(
                "Unknown configuration key %r — ignored. Expected one of: %s",
                key,
                ", ".join(sorted(SCHEMA)),
            )
            continue

        # bool is an int subclass; accepting True for a count would be nonsense.
        if isinstance(value, bool) and bool not in spec.types:
            problems.append(f"{key}: expected {spec.describe()}, got a boolean")
            continue

        if not isinstance(value, spec.types):
            problems.append(
                f"{key}: expected {spec.describe()}, got {type(value).__name__}"
            )
            continue

        if isinstance(value, (int, float)):
            if spec.minimum is not None and value < spec.minimum:
                problems.append(f"{key}: must be >= {spec.minimum}, got {value}")
            if spec.maximum is not None and value > spec.maximum:
                problems.append(f"{key}: must be <= {spec.maximum}, got {value}")

        if isinstance(value, str) and not value.strip():
            problems.append(f"{key}: must not be empty")
        elif spec.choices and value not in spec.choices:
            problems.append(
                f"{key}: must be one of {', '.join(spec.choices)}, got {value!r}"
            )

        if key == "profile":
            problems.extend(validate_profile(value))
        if key == "stakes" and isinstance(value, list):
            problems.extend(validate_stakes(value))
        if key == "alerts":
            problems.extend(validate_alerts(value))
        if key == "prices":
            problems.extend(validate_prices(value))
        if key == "x":
            problems.extend(validate_x(value))
        if key == "papers":
            problems.extend(validate_papers(value))
        if key == "feed_collections":
            problems.extend(validate_feed_collections(value))
        if key == "source" and isinstance(value, list):
            problems.extend(validate_source(value))

    for key, spec in sorted(SCHEMA.items()):
        if spec.required and key not in config:
            problems.append(f"{key}: required but missing")

    x = config.get("x")
    if isinstance(x, dict) and "monthly_budget" in x:
        prices = config.get("prices")
        sources = prices.get("sources") if isinstance(prices, dict) else None
        units = sources.get("x") if isinstance(sources, dict) else None
        if not isinstance(units, dict) or "post_read" not in units:
            problems.append(
                "x.monthly_budget: needs prices.sources.x.post_read, the price of one "
                "post read, to know when the budget is spent"
            )

    if _names_source(config, "papers"):
        papers = config.get("papers")
        disciplines = papers.get("disciplines") if isinstance(papers, dict) else None
        if disciplines is None or disciplines == []:
            problems.append(
                "papers.disciplines: research papers need at least one discipline. "
                "Expected some of: " + ", ".join(_discipline_ids())
            )

    if config.get("youtube_video_analysis") is True and not config.get(
        "youtube_video_model"
    ):
        problems.append(
            "youtube_video_model: required when youtube_video_analysis is on; "
            "name a current Gemini model"
        )

    return problems


def _discipline_ids() -> list[str]:
    from .sources.papers_catalog import load_disciplines

    return list(load_disciplines())


def required_credentials(config: dict[str, Any]) -> dict[str, list[str]]:
    """Return the environment variables the resolved configuration will need.

    Names only — never values.  Reported by ``dailyscout check`` so a user can
    see what to set without running the pipeline and paying for LLM calls.

    Unknown adapter names are reported as such rather than raising: the check
    command's job is to describe problems, not to fail on the first one.
    """
    wanted = {
        "llm": (config.get("llm_provider", "claude"), _LLM_CREDENTIALS),
        "delivery": (config.get("delivery_platform", "slack"), _DELIVERY_CREDENTIALS),
    }
    from .alerts import alert_limit, alert_platform, digest_platform

    if config.get("stakes") and alert_limit(config):
        platform = alert_platform(config)
        if platform != digest_platform(config):
            wanted["alerts"] = (platform, _DELIVERY_CREDENTIALS)
    result: dict[str, list[str]] = {}
    for kind, (name, table) in wanted.items():
        result[f"{kind}:{name}"] = list(table.get(name, []))
    names = config.get("source", "rss")
    for name in names if isinstance(names, list) else [names]:
        if name in _SOURCE_CREDENTIALS:
            result[f"source:{name}"] = list(_SOURCE_CREDENTIALS[name])
    if config.get("youtube_video_analysis") is True:
        # Videos are watched by Gemini whatever llm_provider is (ADR-0027).
        result["video:gemini"] = list(_LLM_CREDENTIALS["gemini"])
    return result


_SOURCE_CREDENTIALS: dict[str, list[str]] = {
    "x": ["X_BEARER_TOKEN"],
}

_LLM_CREDENTIALS: dict[str, list[str]] = {
    "claude": ["ANTHROPIC_API_KEY"],
    "openai": ["OPENAI_API_KEY"],
    "gemini": ["GOOGLE_API_KEY"],
    "litellm": [],
}

_DELIVERY_CREDENTIALS: dict[str, list[str]] = {
    "slack": ["SLACK_WEBHOOK_URL"],
    "teams": ["TEAMS_WEBHOOK_URL"],
    "googlechat": ["GOOGLE_CHAT_WEBHOOK_URL"],
    "email": [
        "EMAIL_SMTP_HOST",
        "EMAIL_USERNAME",
        "EMAIL_PASSWORD",
        "EMAIL_FROM",
        "EMAIL_TO",
    ],
}

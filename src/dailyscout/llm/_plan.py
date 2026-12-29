# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Planning a question before the knowledge base is searched (ADR-0032, 1. Planning).

Each adapter supplies only how to call its provider and read the tool answer;
the prompt and the validation live here. The question is untrusted (it may come
from another program over MCP), so it is framed as an escaped element, and the
answer is validated field by field: a plan can only steer which stored articles
are selected, never add one.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from typing import Any

from ..helpers import _call_with_retry
from ..kb.areas import AREAS
from ..models import Stake
from ..stakes import named_stakes
from ._answer import QUESTION_NOTICE, check_question
from ._mark import stake_xml
from ._shared import _escape, _ignore
from .base import QuestionPlan

logger = logging.getLogger(__name__)

TOOL_NAME = "plan_search"
TOOL_DESCRIPTION = (
    "Plan the search of a knowledge base of news articles for the reader's "
    "question: search terms, the world areas it concerns, and how recent."
)
MAX_TERMS = 24
MAX_TERM = 40
MAX_DAYS = 3650
NO_AREA = "none"

PLAN_SYSTEM = (
    "You plan the search of one reader's knowledge base of news articles for a "
    "question. You do not answer the question.\n\n"
    f"Give at most {MAX_TERMS} search terms, each a word or short phrase of at most "
    f"{MAX_TERM} characters, that an article answering the question would use: "
    "synonyms, narrower and broader terms, names of technologies, products, rules, "
    "regulators and bodies, in English and, when the question is in another "
    "language, in that language too.\n\n"
    "List the world areas the question asks about or compares, from this list "
    "only: " + "; ".join(AREAS) + ". Give focus_area when the reader wants to apply "
    "what they learn to one of those areas, else 'none'. Give since_days when the "
    "question implies how recent the articles should be (for example 365 for "
    "'current' or 'now', 90 for 'lately'), else 0. Set wants_suggestions when "
    "the question asks what to do, apply, adopt or consider.\n\n" + QUESTION_NOTICE
)


#: Added only when the question names something the reader has at stake.
STAKES_NOTICE = (
    "The question names something the reader has at stake. The <stake> elements say "
    "what it is and what it depends on: give search terms for those as well."
)


def build_plan_system(stakes: Sequence[Stake]) -> str:
    """The system prompt, still ending with the notice about the question."""
    if not stakes:
        return PLAN_SYSTEM
    planning = PLAN_SYSTEM.removesuffix(QUESTION_NOTICE)
    return f"{planning}{STAKES_NOTICE}\n\n{QUESTION_NOTICE}"


def tool_parameters() -> dict[str, Any]:
    """The tool's JSON schema."""
    return {
        "type": "object",
        "properties": {
            "terms": {
                "type": "array",
                "maxItems": MAX_TERMS,
                "items": {"type": "string", "maxLength": MAX_TERM},
            },
            "areas": {
                "type": "array",
                "items": {"type": "string", "enum": list(AREAS)},
            },
            # "none" and 0 stand for null: not every provider's schema takes
            # a union type.
            "focus_area": {"type": "string", "enum": [*AREAS, NO_AREA]},
            "since_days": {"type": "integer", "minimum": 0, "maximum": MAX_DAYS},
            "wants_suggestions": {"type": "boolean"},
        },
        "required": ["terms", "areas", "focus_area", "since_days", "wants_suggestions"],
    }


def format_prompt(question: str, stakes: Sequence[Stake] = ()) -> str:
    """The question as an escaped element, then each stake it names as one."""
    parts = [f"Call the {TOOL_NAME} tool.", f"<question>{_escape(question)}</question>"]
    return "\n\n".join(
        [*parts, *(stake_xml(n, stake) for n, stake in enumerate(stakes, 1))]
    )


def apply_plan(raw: Any, private: bool = False) -> QuestionPlan:
    """Validate the model's plan field by field; anything invalid is dropped and logged.

    With *private*, when the prompt described a stake, without what it held.
    """
    plan = QuestionPlan()
    if not isinstance(raw, dict):
        _ignore("plan", raw, "not an object", private)
        return plan
    terms = raw.get("terms")
    seen: set[str] = set()
    for term in terms if isinstance(terms, list) else []:
        text = " ".join(term.split()) if isinstance(term, str) else ""
        if not 0 < len(text) <= MAX_TERM:
            _ignore("plan", term, "search term missing or too long", private)
            continue
        if text.casefold() in seen:
            continue
        if len(plan.terms) == MAX_TERMS:
            _ignore("plan", term, f"more than {MAX_TERMS} search terms", private)
            continue
        seen.add(text.casefold())
        plan.terms.append(text)
    areas = raw.get("areas")
    for area in areas if isinstance(areas, list) else []:
        if area not in AREAS:
            _ignore("plan", area, "not one of the areas", private)
        elif area not in plan.areas:
            plan.areas.append(area)
    focus = raw.get("focus_area")
    if focus not in (None, NO_AREA):
        if focus in AREAS:
            plan.focus_area = focus
        else:
            _ignore("plan", focus, "focus area not one of the areas", private)
    days = raw.get("since_days")
    if days not in (None, 0):
        if (
            isinstance(days, int)
            and not isinstance(days, bool)
            and 1 <= days <= MAX_DAYS
        ):
            plan.since_days = days
        else:
            _ignore(
                "plan",
                days,
                f"since_days not a whole number from 1 to {MAX_DAYS}",
                private,
            )
    plan.wants_suggestions = raw.get("wants_suggestions") is True
    return plan


def plan_with(
    question: str,
    config: dict[str, Any],
    model: str,
    request: Callable[[str, str, str], Any],
    parse: Callable[[Any], dict[str, Any] | None],
    record: Callable[[str, Any], None],
) -> QuestionPlan:
    """Make the one planning call and validate its answer.

    *request* ``(system, prompt, model)`` makes the provider call, *parse*
    returns the tool's arguments (or ``None``), and *record* records its
    usage (ADR-0020). A failed call or a response without the tool call raises,
    so the caller can fall back to the question's own words.
    """
    question = check_question(question)
    max_attempts: int = config.get("retry_max_attempts", 3)
    # Only a stake the question names is sent, and none that has ended (ADR-0036).
    stakes, _ = named_stakes(question, config)
    system, prompt = build_plan_system(stakes), format_prompt(question, stakes)

    def _call() -> Any:
        return request(system, prompt, model)

    response = _call_with_retry(_call, max_attempts=max_attempts)
    record(model, response)
    tool_input = parse(response)
    if not tool_input:
        raise RuntimeError("The model's response carried no plan.")
    plan = apply_plan(tool_input, private=bool(stakes))
    logger.info(
        "Planned the search: %d term(s), areas %s%s%s",
        len(plan.terms),
        ", ".join(plan.areas) or "none",
        f", focus {plan.focus_area}" if plan.focus_area else "",
        f", the last {plan.since_days} days" if plan.since_days else "",
    )
    return plan

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Marking, while scoring, which stakes an article may concern (ADR-0034).

Scoring already reads every new article, so it is asked one more thing: which
of the reader's stakes each article *may* concern. The marked ones are then
judged properly, with their text. Without stakes, both functions here return
what they were given, so prompts and tools stay as they were (@AC-impact-9).
"""

from __future__ import annotations

import copy
from collections.abc import Sequence
from typing import Any

from ..models import Stake
from ._shared import UNTRUSTED_NOTICE, _escape

#: What each scored article's answer gains. The bounds are checked in
#: ``_shared.apply_scores_to_batch``, as for every other part of the answer.
MARKS_SCHEMA: dict[str, Any] = {
    "type": "array",
    "items": {"type": "integer"},
    "description": "Numbers of the stakes this article may concern; empty if none.",
}

_INSTRUCTIONS = (
    "The reader has the following at stake. For each article, also return in "
    "`stakes` the number of every stake the article may concern: anything it "
    "reports that could touch what the stake is or something it depends on, even "
    "indirectly. Cast a wide net: when in doubt, include the stake, because each "
    "article you name is checked afterwards. Return an empty list when none "
    "applies. This is separate from the score: never raise or lower a score, or "
    "change a category, because of a stake, and never mention one in the reasoning."
)


def stake_xml(number: int, stake: Stake) -> str:
    fields = [("name", stake.name), ("about", stake.about)]
    if stake.depends_on:
        fields.append(("depends_on", "; ".join(stake.depends_on)))
    body = "\n".join(f"<{name}>{_escape(value)}</{name}>" for name, value in fields)
    return f'<stake number="{number}">\n{body}\n</stake>'


def with_stakes(system: str, stakes: Sequence[Stake]) -> str:
    """*system* asking for marks too, still ending with the untrusted notice."""
    if not stakes:
        return system
    listed = "\n".join(stake_xml(n, stake) for n, stake in enumerate(stakes, 1))
    scoring = system.removesuffix(UNTRUSTED_NOTICE).rstrip()
    return f"{scoring}\n\n{_INSTRUCTIONS}\n\n{listed}\n\n{UNTRUSTED_NOTICE}"


def with_marks(parameters: dict[str, Any], stakes: Sequence[Stake]) -> dict[str, Any]:
    """The scoring tool's JSON schema, each result gaining required ``stakes``."""
    if not stakes:
        return parameters
    marking = copy.deepcopy(parameters)
    result = marking["properties"]["results"]["items"]
    result["properties"]["stakes"] = copy.deepcopy(MARKS_SCHEMA)
    result["required"].append("stakes")
    return marking

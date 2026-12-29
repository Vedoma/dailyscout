# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Forcing a tool call where the model allows it, and asking where it does not.

Every answer Daily Scout reads is the input of one tool. Most models can be made
to call it; newer ones, Claude Sonnet 5.5 and later among them, refuse a request
that tries to, with HTTP 400. The prompts name the tool, so those are asked
instead. Forcing stays the first choice: it cannot be answered with prose, and
some models think less, and so cost less, when forced.
"""

import logging
from collections.abc import Callable, Iterable
from typing import Any

logger = logging.getLogger(__name__)


class ToolChoice:
    """Makes a tool call, remembering which models refuse to be forced."""

    def __init__(self, refusing: Iterable[str] = ()) -> None:
        """*refusing* names models known to refuse, to save them the first try."""
        self._refusing = set(refusing)

    def call(
        self, model: str, forced: Callable[[], Any], asked: Callable[[], Any]
    ) -> Any:
        """The response of *forced*, or of *asked* when *model* refuses the first.

        Any HTTP 400 counts as a possible refusal, whatever it says: providers
        word it differently. If *asked* fails too, the request was wrong in some
        other way; that error is raised and nothing is remembered.
        """
        if model not in self._refusing:
            try:
                return forced()
            except Exception as exc:  # noqa: BLE001 - each SDK has its own type
                if getattr(exc, "status_code", None) != 400:
                    raise
            response = asked()
            self._refusing.add(model)
            logger.info("%s cannot be forced to call a tool; asking instead", model)
            return response
        return asked()

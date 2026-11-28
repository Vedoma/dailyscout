# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Article text for summaries (ADR-0017).

Off unless ``fetch_article_text`` is set. Text extraction needs the optional
``fulltext`` extra, whose absence is reported before any work is done.
"""

import importlib.util
from typing import Any

#: The module the ``fulltext`` extra provides.
EXTRACTOR_MODULE = "trafilatura"

MISSING_EXTRA = (
    "fetch_article_text: needs the optional trafilatura package. "
    'Install it with: pip install "dailyscout[fulltext]" '
    "(in a source checkout: uv sync --extra fulltext), or set fetch_article_text to false"
)


def missing_extra(config: dict[str, Any]) -> str | None:
    """The problem to report when article text is on but cannot be extracted.

    Returns:
        A one-line problem naming the extra, or ``None`` when article text is
        off or the extra is installed.
    """
    if not config.get("fetch_article_text"):
        return None
    if importlib.util.find_spec(EXTRACTOR_MODULE) is None:
        return MISSING_EXTRA
    return None

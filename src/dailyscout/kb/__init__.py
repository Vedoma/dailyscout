# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The knowledge base built from delivered history (ADR-0023)."""

from __future__ import annotations

import os
from typing import Any

from ..store.sqlite import default_store_path

KB_DIRECTORY = "knowledge-base"


def resolve_kb_path(config: dict[str, Any]) -> str:
    """Return where the knowledge base lives.

    ``kb_path`` when set; otherwise a ``knowledge-base`` directory beside the
    store file, so the reader's history and what is built from it sit together.
    Nothing is created here.
    """
    configured = config.get("kb_path")
    if configured:
        return os.path.expanduser(str(configured))
    store_path = config.get("store_path") or default_store_path()
    return os.path.join(os.path.dirname(os.path.abspath(store_path)), KB_DIRECTORY)

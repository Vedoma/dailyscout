# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""``dailyscout kb build``: extract, render and write the knowledge base (ADR-0023).

Two steps. *Extract* sends the delivered articles not yet extracted to the
model, at most ``kb_max_articles_per_build`` of them, and stores the answers.
*Render* writes every page from what is stored, with no model call, so a build
with nothing new costs nothing and gives the same files (``@AC-kb-3``).

The reader owns ``notes/`` and anything else the build did not write: a file
the build would overwrite but has no record of writing stops it before
anything is written (``@AC-kb-5``).
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config import ConfigError, load_config
from ..impact_report import recorded_stakes
from ..llm.base import LLMAdapter
from ..plugins import (
    AdapterNotFoundError,
    MissingCredentialError,
    create_llm,
    create_store,
)
from ..profile import resolve_profile
from ..store.base import ArticleStore, KBMention, StoreError
from . import resolve_kb_path
from .render import render_for_config

logger = logging.getLogger(__name__)

MANIFEST = ".dailyscout-kb.json"
# 2 since ADR-0031 added topic and area pages; the file list is read the
# same way, so a format-1 manifest is still honoured.
MANIFEST_FORMAT = 2
NOTES = "notes"


class OwnershipError(RuntimeError):
    """A file the build would write exists, and the build did not write it."""


def main(config_path: str | None = None, verbose: bool = False) -> int:
    """Build or update the knowledge base; return the exit code (0 or 1)."""
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    started = time.monotonic()

    try:
        config = load_config(config_path)
    except ConfigError as exc:
        logger.error("%s", exc)
        return 1
    except json.JSONDecodeError as exc:
        logger.error("%s is not valid JSON: %s", config_path or "config.json", exc)
        return 1
    for warning in resolve_profile(config)[1]:
        logger.warning("%s", warning)

    try:
        store = create_store(config)
        store.open(config)
    except (AdapterNotFoundError, StoreError) as exc:
        logger.error("%s", exc)
        return 1

    try:
        return _build(config, store)
    finally:
        store.close()
        logger.info(
            "Knowledge base build finished in %d s", round(time.monotonic() - started)
        )


def _scope(config: dict[str, Any]) -> dict[str, str]:
    """``kb_pending``'s scope argument, passed only when it is not the default.

    A third-party store written before ADR-0031 takes no scope; it keeps
    working for a reader who has not chosen ``kb_scope: "kept"``.
    """
    return {"scope": "kept"} if config.get("kb_scope") == "kept" else {}


def _build(config: dict[str, Any], store: ArticleStore) -> int:
    try:
        store.kb_sync_delivered()
        pending_count = store.kb_pending_count(**_scope(config))
        snapshot = store.kb_snapshot()
    except NotImplementedError as exc:
        logger.error("%s.", exc)
        return 1
    except StoreError as exc:
        logger.error("%s", exc)
        return 1

    if pending_count == 0 and not snapshot.citations:
        logger.info(
            "Nothing to build from yet: no delivered or kept articles. Nothing written."
            if _scope(config)
            else "Nothing to build from yet: no delivered articles. Nothing written."
        )
        return 0

    extracted = 0
    if pending_count:
        outcome = _extract(config, store, pending_count)
        if outcome is None:
            return 1
        extracted = outcome
        snapshot = store.kb_snapshot()

    files = render_for_config(snapshot, config, recorded_stakes(store))
    if not files:
        logger.error("No article could be extracted, so there is nothing to write.")
        return 1

    root = Path(resolve_kb_path(config))
    try:
        written, removed = write_files(root, files)
    except (OwnershipError, OSError, ValueError) as exc:
        logger.error("%s", exc)
        return 1

    logger.info(
        "Knowledge base at %s: %d file(s), %d written, %d removed; "
        "%d article(s) extracted this build.",
        root,
        len(files),
        written,
        removed,
        extracted,
    )
    if pending_count and not extracted:
        logger.error(
            "No new article could be extracted; they are left for a later build."
        )
        return 1
    return 0


def _extract(
    config: dict[str, Any], store: ArticleStore, pending_count: int
) -> int | None:
    """Extract the next articles and store the answers; ``None`` on failure."""
    try:
        llm = create_llm(config)
    except (AdapterNotFoundError, MissingCredentialError, ImportError) as exc:
        logger.error("%s", exc)
        return None
    if type(llm).extract_mentions is LLMAdapter.extract_mentions:
        logger.error("%s does not support the knowledge base.", type(llm).__name__)
        return None

    limit: int = config.get("kb_max_articles_per_build", 300)
    pending = store.kb_pending(limit, **_scope(config))
    if pending_count > len(pending):
        logger.info(
            "Extracting %d of %d new article(s); %d left for later builds "
            "(kb_max_articles_per_build is %d).",
            len(pending),
            pending_count,
            pending_count - len(pending),
            limit,
        )
    else:
        logger.info("Extracting %d new article(s).", len(pending))

    from ..pipeline import _log_usage

    try:
        results = llm.extract_mentions([p.article for p in pending], config)
    finally:
        _log_usage(llm, config, store, "kb build")

    # Matched by identity: the adapter returns the very articles it was given.
    by_article = {id(result.article): result for result in results}
    done = [p for p in pending if id(p.article) in by_article]
    mentions: list[KBMention] = []
    for item in done:
        result = by_article[id(item.article)]
        link = item.article.link
        mentions += [
            KBMention(link, "organisation", o.name, o.statement)
            for o in result.organisations
        ]
        mentions += [KBMention(link, "theme", theme) for theme in result.themes]
        mentions += [
            KBMention(link, "topic", t.name, t.statement) for t in result.topics
        ]
        mentions += [
            KBMention(link, "place", p.name, p.statement) for p in result.places
        ]
    if len(done) < len(pending):
        logger.warning(
            "%d article(s) could not be extracted and are left for a later build.",
            len(pending) - len(done),
        )

    try:
        store.kb_record_build(datetime.now(timezone.utc).isoformat(), done, mentions)
    except StoreError as exc:
        logger.error("%s", exc)
        return None
    return len(done)


def _read_manifest(root: Path) -> set[str]:
    path = root / MANIFEST
    if not path.exists():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        files = data["files"]
        if not all(isinstance(f, str) for f in files):
            raise TypeError("file names must be strings")
    except (ValueError, KeyError, TypeError) as exc:
        raise ValueError(
            f"{path} is not a manifest this build can read ({exc}); "
            "move it aside to rebuild from scratch."
        ) from None
    return set(files)


def write_files(root: Path, files: dict[str, str]) -> tuple[int, int]:
    """Write *files* under *root*, honouring ownership; return (written, removed).

    Raises:
        OwnershipError: A file the build would write exists but is not in the
            manifest. Nothing has been written.
    """
    owned = _read_manifest(root)
    for relative in files:
        if relative.split("/")[0] == NOTES or ".." in relative.split("/"):
            raise ValueError(
                f"Refusing to write {relative}: outside the build's files."
            )
    foreign = sorted(
        relative
        for relative in files
        if relative not in owned and os.path.lexists(root / relative)
    )
    if foreign:
        raise OwnershipError(
            f"{root / foreign[0]} exists and was not written by dailyscout kb build. "
            "Nothing was written. Move or rename it, then build again."
            + (f" ({len(foreign) - 1} more such file(s).)" if len(foreign) > 1 else "")
        )

    written = 0
    for relative, content in files.items():
        path = root / relative
        if path.exists() and path.read_text(encoding="utf-8") == content:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        written += 1

    removed = 0
    for relative in sorted(owned - set(files)):
        parts = relative.split("/")
        if parts[0] == NOTES or ".." in parts:
            continue
        path = root / relative
        if path.is_file():
            path.unlink()
            removed += 1

    manifest = {"format": MANIFEST_FORMAT, "files": sorted(files)}
    (root / MANIFEST).write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return written, removed

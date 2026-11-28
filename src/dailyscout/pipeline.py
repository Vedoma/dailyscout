# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Core pipeline orchestration for Daily Scout."""

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from .article_text import add_article_text, missing_extra
from .config import ConfigError, load_config
from .delivery.base import DeliveryAdapter
from .plugins import (
    AdapterNotFoundError,
    MissingCredentialError,
    create_delivery,
    create_llm,
    create_source,
    create_store,
)
from .profile import resolve_profile
from .store.base import StoreError

logger = logging.getLogger(__name__)


def main(
    config_path: str | None = None,
    dry_run: bool = False,
    verbose: bool = False,
) -> int:
    """Run the full fetch → filter → summarise → deliver pipeline.

    Orchestrates the four pipeline stages:

    1. **Fetch** — pull articles from configured RSS sources.
    2. **Filter** — score and categorize via the selected LLM adapter.
    3. **Summarize** — generate concise summaries for top-N articles.
    4. **Deliver** — format and send the digest to the configured platform.

    Args:
        config_path: Path to config file.  ``None`` falls through to
            :func:`~dailyscout.config.load_config` default resolution.
        dry_run: If ``True``, skip delivery and print filtered results to
            stdout instead.
        verbose: If ``True``, set log level to ``DEBUG``.

    Returns:
        ``0`` on success, ``1`` on failure (missing env vars, no articles,
        delivery error, etc.).
    """
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    logger.info("Starting Tech/Business News Digest Bot")
    logger.info(
        "Run time: %s UTC", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    )

    try:
        config = load_config(config_path)
    except ConfigError as exc:
        # Every problem, named, without a stack trace: the same report
        # `dailyscout check` gives, and nothing has been fetched yet.
        logger.error("%s", exc)
        return 1
    except json.JSONDecodeError as exc:
        logger.error("%s is not valid JSON: %s", config_path or "config.json", exc)
        return 1

    # Resolved here only to surface warnings, once per run; the prompt builders
    # resolve it again for themselves.
    for warning in resolve_profile(config)[1]:
        logger.warning("%s", warning)

    # Article text needs an optional extra; refuse before anything is fetched
    # rather than after scoring (ADR-0017, @AC-fulltext-6).
    if extra_problem := missing_extra(config):
        logger.error("%s", extra_problem)
        return 1

    # Adapters are resolved before any network work, so a configuration error
    # fails fast rather than after a full fetch.  Delivery is skipped entirely
    # in a dry run, which is what lets one run without delivery credentials.
    try:
        source = create_source(config)
        llm = create_llm(config)
        delivery: DeliveryAdapter | None = None if dry_run else create_delivery(config)
        store = create_store(config)
        store.open(config)
    except (AdapterNotFoundError, MissingCredentialError, StoreError) as exc:
        logger.error("%s", exc)
        return 1
    except ImportError as exc:
        # A provider whose optional SDK is not installed. The adapter's own
        # message says which extra provides it.
        logger.error("%s", exc)
        return 1

    articles = source.fetch(config)
    if not articles:
        logger.warning("No articles found. Exiting.")
        return 1

    before = len(articles)
    articles = [a for a in articles if not store.has_delivered(a.link)]
    if before != len(articles):
        logger.info("Skipping %d article(s) already delivered", before - len(articles))
    if not articles:
        logger.warning("No new articles since the last run. Exiting.")
        return 1

    filtered = llm.filter_and_categorize(articles, config)
    if not filtered:
        logger.warning("No relevant articles after filtering. Exiting.")
        return 1

    if dry_run:
        print(f"[dry-run] {len(filtered)} articles passed filtering:")
        for article in filtered:
            print(f"  [{article.category}] {article.title}")
        return 0

    # Past this point dry_run is False, so delivery was assigned above.
    if delivery is None:  # pragma: no cover — unreachable; narrows type for mypy
        return 1
    # Only now, for the articles that made the digest (ADR-0017).
    if config.get("fetch_article_text"):
        add_article_text(filtered, config)
    summarized = llm.generate_summaries(filtered, config)
    message = delivery.format_message(summarized)

    if not delivery.deliver(message):
        return 1

    # Recorded only now: "seen" means delivered, never merely fetched, so a
    # failed delivery cannot silently lose stories nobody read (@AC-memory-2).
    try:
        store.record_delivery(summarized)
    except StoreError as exc:
        # The digest is already out, so this cannot be undone - only made
        # loud. Without a record the next run will send these articles again,
        # and the person running it should know why (@AC-memory-8).
        logger.error(
            "The digest was delivered, but could not be recorded: %s. "
            "The next run may deliver these %d article(s) again.",
            exc,
            len(summarized),
        )
        return 1
    _prune(store, config)
    store.close()

    logger.info("Done!")
    return 0


def _prune(store: Any, config: dict) -> None:
    """Drop history past the retention bound.

    Housekeeping must never cost the user their digest (``@AC-memory-7``), so a
    pruning failure is logged and swallowed — the digest has already been
    delivered by this point.
    """
    days = config.get("retention_days", 90)
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    try:
        removed = store.prune(cutoff)
    except Exception as exc:  # noqa: BLE001 - see docstring
        logger.warning("Could not prune stored history: %s", exc)
        return
    if removed:
        logger.info("Pruned %d record(s) older than %d days", removed, days)

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Core pipeline orchestration for Daily Scout."""

import logging
from datetime import datetime, timezone

from .config import load_config
from .delivery.base import DeliveryAdapter
from .plugins import (
    AdapterNotFoundError,
    MissingCredentialError,
    create_delivery,
    create_llm,
    create_source,
)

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

    config = load_config(config_path)

    # Adapters are resolved before any network work, so a configuration error
    # fails fast rather than after a full fetch.  Delivery is skipped entirely
    # in a dry run, which is what lets one run without delivery credentials.
    try:
        source = create_source(config)
        llm = create_llm(config)
        delivery: DeliveryAdapter | None = None if dry_run else create_delivery(config)
    except (AdapterNotFoundError, MissingCredentialError) as exc:
        logger.error("%s", exc)
        return 1

    articles = source.fetch(config)
    if not articles:
        logger.warning("No articles found. Exiting.")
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
    summarized = llm.generate_summaries(filtered, config)
    message = delivery.format_message(summarized)

    if not delivery.deliver(message):
        return 1

    logger.info("Done!")
    return 0

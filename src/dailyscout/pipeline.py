# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Core pipeline orchestration for Daily Scout."""

import logging
import os
from datetime import datetime, timezone

from .config import load_config
from .delivery.base import DeliveryAdapter
from .llm.base import LLMAdapter
from .sources.rss import RSSSource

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

    source = RSSSource()
    llm = _build_llm_adapter(config)
    if llm is None:
        return 1

    delivery: DeliveryAdapter | None = None
    if not dry_run:
        delivery = _build_delivery_adapter(config)
        if delivery is None:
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


def _build_llm_adapter(config: dict) -> LLMAdapter | None:
    """Instantiate the LLM adapter requested in ``config["llm_provider"]``.

    Imports are deferred so that provider-specific dependencies are only
    required when actually used.

    Args:
        config: Pipeline configuration dictionary.

    Returns:
        An :class:`~dailyscout.llm.base.LLMAdapter` instance, or ``None``
        if the required API key environment variable is missing.
    """
    provider = config.get("llm_provider", "claude")

    if provider == "openai":
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            logger.error("OPENAI_API_KEY not set")
            return None
        from .llm.openai import OpenAIAdapter

        return OpenAIAdapter(api_key=api_key)

    if provider == "gemini":
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            logger.error("GOOGLE_API_KEY not set")
            return None
        from .llm.gemini import GeminiAdapter

        return GeminiAdapter(api_key=api_key)

    if provider == "litellm":
        from .llm.litellm import LiteLLMAdapter

        return LiteLLMAdapter()

    # default: claude
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        logger.error("ANTHROPIC_API_KEY not set")
        return None
    from .llm.claude import ClaudeAdapter

    return ClaudeAdapter(api_key=api_key)


def _build_delivery_adapter(config: dict) -> DeliveryAdapter | None:
    """Instantiate the delivery adapter requested in ``config["delivery_platform"]``.

    Imports are deferred so that platform-specific code is only loaded when
    the platform is selected.

    Args:
        config: Pipeline configuration dictionary.

    Returns:
        A :class:`~dailyscout.delivery.base.DeliveryAdapter` instance, or
        ``None`` if the required environment variable is missing.
    """
    platform = config.get("delivery_platform", "slack")

    if platform == "teams":
        webhook_url = os.environ.get("TEAMS_WEBHOOK_URL")
        if not webhook_url:
            logger.error("TEAMS_WEBHOOK_URL not set")
            return None
        from .delivery.teams import TeamsAdapter

        return TeamsAdapter(webhook_url=webhook_url)

    if platform == "googlechat":
        webhook_url = os.environ.get("GOOGLE_CHAT_WEBHOOK_URL")
        if not webhook_url:
            logger.error("GOOGLE_CHAT_WEBHOOK_URL not set")
            return None
        from .delivery.googlechat import GoogleChatAdapter

        return GoogleChatAdapter(webhook_url=webhook_url)

    if platform == "email":
        from .delivery.email import EmailAdapter

        return EmailAdapter.from_env()

    # default: slack
    webhook_url = os.environ.get("SLACK_WEBHOOK_URL")
    if not webhook_url:
        logger.error("SLACK_WEBHOOK_URL not set")
        return None
    from .delivery.slack import SlackAdapter

    return SlackAdapter(webhook_url=webhook_url)

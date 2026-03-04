"""Core pipeline orchestration for Daily Scout."""

import logging
import os
from datetime import datetime, timezone

from .config import load_config
from .delivery.slack import SlackAdapter
from .llm.claude import ClaudeAdapter
from .sources.rss import RSSSource

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def main() -> int:
    """Run the full fetch → filter → summarise → deliver pipeline.

    Returns 0 on success, 1 on failure.
    """
    logger.info("Starting Tech/Business News Digest Bot")
    logger.info(
        "Run time: %s UTC", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    )

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    webhook_url = os.environ.get("SLACK_WEBHOOK_URL")

    if not api_key:
        logger.error("ANTHROPIC_API_KEY not set")
        return 1
    if not webhook_url:
        logger.error("SLACK_WEBHOOK_URL not set")
        return 1

    config = load_config()

    source = RSSSource()
    llm = ClaudeAdapter(api_key=api_key)
    delivery = SlackAdapter(webhook_url=webhook_url)

    articles = source.fetch(config)
    if not articles:
        logger.warning("No articles found. Exiting.")
        return 1

    filtered = llm.filter_and_categorize(articles, config)
    if not filtered:
        logger.warning("No relevant articles after filtering. Exiting.")
        return 1

    summarized = llm.generate_summaries(filtered, config)
    message = delivery.format_message(summarized)

    if not delivery.deliver(message):
        return 1

    logger.info("Done!")
    return 0

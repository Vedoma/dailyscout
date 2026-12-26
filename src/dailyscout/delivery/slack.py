# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Slack delivery adapter using Incoming Webhooks."""

import logging
from datetime import datetime
from typing import Any

import requests

from ..helpers import error_name
from ..models import NewsArticle
from ..safe_text import is_web_link, slack_link, slack_text
from ..schedule import daily_title
from .base import DeliveryAdapter

logger = logging.getLogger(__name__)

_REGION_EMOJI: dict[str, str] = {
    "APAC": "🌏",
    "EMEA": "🌍",
    "US/NORAM": "🌎",
}


class SlackAdapter(DeliveryAdapter):
    """Deliver digests to Slack via an Incoming Webhook URL.

    Formats articles using Slack's Block Kit with sections for Tech and
    Business categories, region emoji indicators, and a footer context block.
    """

    @classmethod
    def from_env(cls) -> "SlackAdapter":
        """Build from ``SLACK_WEBHOOK_URL``."""
        from ..plugins import require_env

        return cls(webhook_url=require_env("SLACK_WEBHOOK_URL", "Slack"))

    def __init__(self, webhook_url: str) -> None:
        """Initialize with a Slack Incoming Webhook URL.

        Args:
            webhook_url: Full Slack webhook URL (from ``SLACK_WEBHOOK_URL``).
        """
        self._webhook_url = webhook_url

    def format_message(self, articles: list[NewsArticle]) -> dict[str, Any]:
        """Format articles as a Slack Block Kit message.

        Args:
            articles: Scored and summarized articles.

        Returns:
            A ``{"blocks": [...]}`` dictionary ready for the webhook POST.
        """
        return self.format_period_message(
            articles,
            daily_title(datetime.now().date()),
        )

    def format_period_message(
        self, articles: list[NewsArticle], title: str
    ) -> dict[str, Any]:
        """Format articles as a Block Kit message headed by *title*.

        The header is a ``plain_text`` block, so the title needs no escaping.
        """
        tech_articles = [a for a in articles if a.category == "Tech"]
        business_articles = [a for a in articles if a.category == "Business"]
        # A category the LLM invented (or none at all) still reaches the
        # reader: the article is delivered and recorded either way, so
        # dropping it here would lose it for good.
        other_articles = [a for a in articles if a.category not in ("Tech", "Business")]

        blocks: list[dict] = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": title,
                    "emoji": True,
                },
            },
            {"type": "divider"},
        ]

        if tech_articles:
            blocks.append(
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": "*🔧 TECH NEWS*"},
                }
            )
            for idx, article in enumerate(tech_articles, 1):
                blocks.extend(self._article_blocks(idx, article))

        if business_articles:
            blocks.append(
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": "*💼 BUSINESS NEWS*"},
                }
            )
            for idx, article in enumerate(business_articles, 1):
                blocks.extend(self._article_blocks(idx, article))

        if other_articles:
            blocks.append(
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": "*📰 OTHER NEWS*"},
                }
            )
            for idx, article in enumerate(other_articles, 1):
                blocks.extend(self._article_blocks(idx, article))

        # Attributed to Daily Scout, not to a model: the adapter is not told
        # which llm_provider produced the digest, and naming one here wrongly
        # credited Claude for digests that OpenAI, Gemini or LiteLLM wrote.
        story_count = len(articles)
        region_count = len({a.region for a in articles})
        stories = "story" if story_count == 1 else "stories"
        regions = "region" if region_count == 1 else "regions"
        blocks.append(
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": (
                            f"Reported by Daily Scout • {story_count} {stories} "
                            f"from {region_count} {regions}"
                        ),
                    }
                ],
            }
        )

        return {"blocks": blocks}

    def deliver(self, message: dict[str, Any]) -> bool:
        """Post the Block Kit message to Slack via the webhook.

        Args:
            message: Payload from :meth:`format_message`.

        Returns:
            ``True`` on HTTP 200, ``False`` otherwise.
        """
        logger.info("Posting to Slack…")
        try:
            response = requests.post(
                self._webhook_url,
                json=message,
                headers={"Content-Type": "application/json"},
                timeout=30,
            )
            if response.status_code == 200:
                logger.info("Successfully posted to Slack!")
                return True
            logger.error(
                "Error posting to Slack: %s — %s", response.status_code, response.text
            )
            return False
        except Exception as e:
            logger.error("Error posting to Slack: %s", error_name(e))
            return False

    @staticmethod
    def _article_blocks(idx: int, article: NewsArticle) -> list[dict]:
        region_emoji = _REGION_EMOJI.get(article.region, "🌐")
        return [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    # Title, summary and source are untrusted: escaped so they
                    # cannot add links or mentions (ADR-0019).
                    "text": (
                        f"*{idx}. {slack_text(article.title)}*\n"
                        f"{slack_text(article.summary)}\n\n"
                        f"_{region_emoji} {slack_text(article.source)} • "
                        f"Score: {article.relevance_score}/10_"
                        + (
                            f"\n<{slack_link(article.link)}|Read more →>"
                            if is_web_link(article.link)
                            else ""
                        )
                    ),
                },
            },
            {"type": "divider"},
        ]

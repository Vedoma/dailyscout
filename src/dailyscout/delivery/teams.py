# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Microsoft Teams delivery adapter using Adaptive Cards webhook format."""

import logging
from datetime import datetime
from typing import Any

import requests

from ..helpers import error_name
from ..models import NewsArticle
from ..safe_text import is_web_link
from ..schedule import daily_title
from .base import DeliveryAdapter

logger = logging.getLogger(__name__)


class TeamsAdapter(DeliveryAdapter):
    """Deliver digests to Microsoft Teams via an Incoming Webhook URL.

    Formats articles using Adaptive Card v1.4 JSON with bold category
    headings and linked article titles.
    """

    @classmethod
    def from_env(cls) -> "TeamsAdapter":
        """Build from ``TEAMS_WEBHOOK_URL``."""
        from ..plugins import require_env

        return cls(webhook_url=require_env("TEAMS_WEBHOOK_URL", "Teams"))

    def __init__(self, webhook_url: str) -> None:
        """Initialize with a Teams Incoming Webhook URL.

        Args:
            webhook_url: Full Teams webhook URL (from ``TEAMS_WEBHOOK_URL``).
        """
        self._webhook_url = webhook_url

    def format_message(self, articles: list[NewsArticle]) -> dict[str, Any]:
        """Format articles as a Teams Adaptive Card message.

        Args:
            articles: Scored and summarized articles.

        Returns:
            An Adaptive Card ``message`` dict ready for the webhook POST.
        """
        return self.format_period_message(
            articles,
            daily_title(datetime.now().date()),
        )

    def format_period_message(
        self, articles: list[NewsArticle], title: str
    ) -> dict[str, Any]:
        """Format articles as an Adaptive Card headed by *title*."""
        tech_articles = [a for a in articles if a.category == "Tech"]
        business_articles = [a for a in articles if a.category == "Business"]
        # A category the LLM invented (or none at all) still reaches the
        # reader: the article is delivered and recorded either way, so
        # dropping it here would lose it for good.
        other_articles = [a for a in articles if a.category not in ("Tech", "Business")]

        body: list[dict] = [
            {
                "type": "TextBlock",
                "size": "Large",
                "weight": "Bolder",
                "text": title,
            }
        ]

        if tech_articles:
            body.append(
                {"type": "TextBlock", "weight": "Bolder", "text": "🔧 TECH NEWS"}
            )
            for article in tech_articles:
                body.append(self._article_block(article))

        if business_articles:
            body.append(
                {"type": "TextBlock", "weight": "Bolder", "text": "💼 BUSINESS NEWS"}
            )
            for article in business_articles:
                body.append(self._article_block(article))

        if other_articles:
            body.append(
                {"type": "TextBlock", "weight": "Bolder", "text": "📰 OTHER NEWS"}
            )
            for article in other_articles:
                body.append(self._article_block(article))

        return {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": {
                        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                        "type": "AdaptiveCard",
                        "version": "1.4",
                        "body": body,
                    },
                }
            ],
        }

    def deliver(self, message: dict[str, Any]) -> bool:
        """Post the Adaptive Card message to Teams via the webhook.

        Args:
            message: Payload from :meth:`format_message`.

        Returns:
            ``True`` on HTTP 200, ``False`` otherwise.
        """
        logger.info("Posting to Microsoft Teams…")
        try:
            response = requests.post(
                self._webhook_url,
                json=message,
                headers={"Content-Type": "application/json"},
                timeout=30,
            )
            if response.status_code == 200:
                logger.info("Successfully posted to Microsoft Teams!")
                return True
            logger.error(
                "Error posting to Teams: %s — %s", response.status_code, response.text
            )
            return False
        except Exception as e:
            logger.error("Error posting to Teams: %s", error_name(e))
            return False

    @staticmethod
    def _article_block(article: NewsArticle) -> dict:
        # TextRuns are never parsed as Markdown, so untrusted title, summary
        # and source text cannot add links or formatting (ADR-0019). The
        # article's own link is the title run's action.
        title: dict = {"type": "TextRun", "text": article.title or ""}
        if is_web_link(article.link):
            title["selectAction"] = {"type": "Action.OpenUrl", "url": article.link}
        return {
            "type": "RichTextBlock",
            "inlines": [
                {
                    "type": "TextRun",
                    "text": f"{article.relevance_score} ",
                    "weight": "Bolder",
                },
                title,
                {"type": "TextRun", "text": f" — {article.summary or ''} "},
                {"type": "TextRun", "text": article.source or "", "italic": True},
            ],
        }

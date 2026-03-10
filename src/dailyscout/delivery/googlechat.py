"""Google Chat delivery adapter using Incoming Webhook format."""

import logging
from datetime import datetime
from typing import Any

import requests

from ..models import NewsArticle
from .base import DeliveryAdapter

logger = logging.getLogger(__name__)


class GoogleChatAdapter(DeliveryAdapter):
    """Deliver digests to Google Chat via an Incoming Webhook URL."""

    def __init__(self, webhook_url: str) -> None:
        self._webhook_url = webhook_url

    def format_message(self, articles: list[NewsArticle]) -> dict[str, Any]:
        """Format articles as a Google Chat text message."""
        tech_articles = [a for a in articles if a.category == "Tech"]
        business_articles = [a for a in articles if a.category == "Business"]

        lines = [
            f"*Daily Tech & Business Digest — {datetime.now().strftime('%B %d, %Y')}*",
            "",
        ]

        if tech_articles:
            lines.append("*🔧 TECH NEWS*")
            for article in tech_articles:
                lines.append(self._article_line(article))
            lines.append("")

        if business_articles:
            lines.append("*💼 BUSINESS NEWS*")
            for article in business_articles:
                lines.append(self._article_line(article))
            lines.append("")

        return {"text": "\n".join(lines).rstrip()}

    def deliver(self, message: dict[str, Any]) -> bool:
        """Post formatted message to Google Chat. Returns True on success."""
        logger.info("Posting to Google Chat…")
        try:
            response = requests.post(
                self._webhook_url,
                json=message,
                headers={"Content-Type": "application/json"},
            )
            if response.status_code == 200:
                logger.info("Successfully posted to Google Chat!")
                return True
            logger.error(
                "Error posting to Google Chat: %s — %s",
                response.status_code,
                response.text,
            )
            return False
        except Exception as e:
            logger.error("Error posting to Google Chat: %s", e)
            return False

    @staticmethod
    def _article_line(article: NewsArticle) -> str:
        return (
            f"*{article.relevance_score}* <{article.link}|{article.title}>"
            f" — {article.summary} _{article.source}_"
        )

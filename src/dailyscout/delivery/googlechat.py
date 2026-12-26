# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Google Chat delivery adapter using Incoming Webhook format."""

import logging
from datetime import datetime
from typing import Any

import requests

from ..helpers import error_name
from ..models import Briefing, NewsArticle
from ..safe_text import chat_link, chat_text, is_web_link
from ..schedule import daily_title
from ._briefing import NO_QUOTE, Entry, by_stake, one_line, statement, stories
from .base import DeliveryAdapter

logger = logging.getLogger(__name__)


class GoogleChatAdapter(DeliveryAdapter):
    """Deliver digests to Google Chat via an Incoming Webhook URL.

    Formats articles as a simple ``{"text": ...}`` payload using Google Chat's
    basic markup (bold with ``*text*`` and inline links).
    """

    @classmethod
    def from_env(cls) -> "GoogleChatAdapter":
        """Build from ``GOOGLE_CHAT_WEBHOOK_URL``."""
        from ..plugins import require_env

        return cls(webhook_url=require_env("GOOGLE_CHAT_WEBHOOK_URL", "Google Chat"))

    def __init__(self, webhook_url: str) -> None:
        """Initialize with a Google Chat Incoming Webhook URL.

        Args:
            webhook_url: Full webhook URL (from ``GOOGLE_CHAT_WEBHOOK_URL``).
        """
        self._webhook_url = webhook_url

    def format_message(self, articles: list[NewsArticle]) -> dict[str, Any]:
        """Format articles as a Google Chat text message.

        Args:
            articles: Scored and summarized articles.

        Returns:
            A ``{"text": "..."}`` dictionary ready for the webhook POST.
        """
        return self.format_period_message(
            articles,
            daily_title(datetime.now().date()),
        )

    def format_period_message(
        self, articles: list[NewsArticle], title: str
    ) -> dict[str, Any]:
        """Format articles as a Google Chat text message headed by *title*."""
        lines = [f"*{chat_text(title)}*", "", *self._news_lines(articles)]
        return {"text": "\n".join(lines).rstrip()}

    def supports_briefing(self) -> bool:
        """Google Chat shows alerts, digests with impacts and quiet notes."""
        return True

    def format_briefing(self, briefing: Briefing) -> dict[str, Any]:
        """Format *briefing* as a Google Chat text message (ADR-0035)."""
        lines = [f"*{chat_text(one_line(briefing.title))}*", ""]
        for stake, entries in by_stake(briefing.impacts):
            lines.append(f"*{chat_text(stake)}*")
            for entry in entries:
                lines.extend([*self._impact_lines(entry), ""])
        lines.extend(self._news_lines(stories(briefing)))
        lines.extend(chat_text(p) for p in statement(briefing))
        return {"text": "\n".join(lines).rstrip()}

    @staticmethod
    def _impact_lines(entry: Entry) -> list[str]:
        lines = [
            f"*{entry.level}* — {chat_text(entry.effect)}",
            chat_text(entry.quote) if entry.quote else NO_QUOTE,
            entry.count,
        ]
        for report in entry.reports:
            title = chat_text(report.title)
            if report.link:
                title = f"<{chat_link(report.link)}|{title}>"
            lines.append(f"• {title}{chat_text(report.where)}")
        return lines

    def _news_lines(self, articles: list[NewsArticle]) -> list[str]:
        tech_articles = [a for a in articles if a.category == "Tech"]
        business_articles = [a for a in articles if a.category == "Business"]
        # A category the LLM invented (or none at all) still reaches the
        # reader: the article is delivered and recorded either way, so
        # dropping it here would lose it for good.
        other_articles = [a for a in articles if a.category not in ("Tech", "Business")]

        lines: list[str] = []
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

        if other_articles:
            lines.append("*📰 OTHER NEWS*")
            for article in other_articles:
                lines.append(self._article_line(article))
            lines.append("")

        return lines

    def deliver(self, message: dict[str, Any]) -> bool:
        """Post the text message to Google Chat via the webhook.

        Args:
            message: Payload from :meth:`format_message`.

        Returns:
            ``True`` on HTTP 200, ``False`` otherwise.
        """
        logger.info("Posting to Google Chat…")
        try:
            response = requests.post(
                self._webhook_url,
                json=message,
                headers={"Content-Type": "application/json"},
                timeout=30,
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
            logger.error("Error posting to Google Chat: %s", error_name(e))
            return False

    @staticmethod
    def _article_line(article: NewsArticle) -> str:
        # Untrusted text cannot open Chat's <…> link or mention syntax (ADR-0019).
        title = chat_text(article.title)
        if is_web_link(article.link):
            title = f"<{chat_link(article.link)}|{title}>"
        return (
            f"*{article.relevance_score}* {title}"
            f" — {chat_text(article.summary)} _{chat_text(article.source)}_"
        )

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Microsoft Teams delivery adapter using Adaptive Cards webhook format."""

import logging
from datetime import datetime
from typing import Any

import requests

from ..helpers import error_name
from ..models import Briefing, NewsArticle
from ..safe_text import is_web_link
from ..schedule import daily_title
from ._briefing import NO_QUOTE, Entry, by_stake, one_line, statement, stories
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
        body: list[dict] = [
            {
                "type": "TextBlock",
                "size": "Large",
                "weight": "Bolder",
                "text": title,
            },
            *self._news(articles),
        ]
        return self._card(body)

    def supports_briefing(self) -> bool:
        """Teams shows alerts, digests with impacts and quiet notes."""
        return True

    def format_briefing(self, briefing: Briefing) -> dict[str, Any]:
        """Format *briefing* as an Adaptive Card (ADR-0035).

        Every text is a ``TextRun``, which is never parsed as Markdown; a
        ``TextBlock`` would be (ADR-0019).
        """
        body = [_text(_run(one_line(briefing.title), size="Large", weight="Bolder"))]
        for stake, entries in by_stake(briefing.impacts):
            body.append({**_text(_run(stake, weight="Bolder")), "separator": True})
            for entry in entries:
                body.extend(self._impact(entry))
        body.extend(self._news(stories(briefing)))
        body.extend(
            {**_text(_run(p)), "separator": i == 0}
            for i, p in enumerate(statement(briefing))
        )
        return self._card(body)

    @staticmethod
    def _impact(entry: Entry) -> list[dict]:
        blocks = [
            _text(_run(entry.level, weight="Bolder"), _run(f" — {entry.effect}")),
            _text(_run(entry.quote, italic=True) if entry.quote else _run(NO_QUOTE)),
            _text(_run(entry.count)),
        ]
        for report in entry.reports:
            title = _run(report.title)
            if report.link:
                title["selectAction"] = {"type": "Action.OpenUrl", "url": report.link}
            blocks.append(_text(_run("• "), title, _run(report.where)))
        return blocks

    def _news(self, articles: list[NewsArticle]) -> list[dict]:
        tech_articles = [a for a in articles if a.category == "Tech"]
        business_articles = [a for a in articles if a.category == "Business"]
        # A category the LLM invented (or none at all) still reaches the
        # reader: the article is delivered and recorded either way, so
        # dropping it here would lose it for good.
        other_articles = [a for a in articles if a.category not in ("Tech", "Business")]

        body: list[dict] = []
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

        return body

    @staticmethod
    def _card(body: list[dict]) -> dict[str, Any]:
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


def _run(text: str, **style: Any) -> dict:
    return {"type": "TextRun", "text": text, **style}


def _text(*runs: dict) -> dict:
    return {"type": "RichTextBlock", "inlines": list(runs)}

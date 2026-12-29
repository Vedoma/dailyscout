# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Slack delivery adapter using Incoming Webhooks."""

import logging
from datetime import datetime
from typing import Any

import requests

from ..helpers import error_name
from ..models import Briefing, NewsArticle
from ..safe_text import is_web_link, slack_link, slack_text
from ..schedule import daily_title
from ._briefing import NO_QUOTE, Entry, by_stake, one_line, statement, stories
from .base import DeliveryAdapter

logger = logging.getLogger(__name__)

_REGION_EMOJI: dict[str, str] = {
    "APAC": "🌏",
    "EMEA": "🌍",
    "US/NORAM": "🌎",
}

#: Slack refuses a message with more blocks, a longer section or a longer header.
_MAX_BLOCKS = 50
_MAX_SECTION = 3000
_MAX_HEADER = 150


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
        blocks = [
            *self._heading(title),
            *self._news_blocks(articles),
            self._context(self._footer(articles)),
        ]
        return {"blocks": blocks}

    def supports_briefing(self) -> bool:
        """Slack shows alerts, digests with impacts and quiet notes."""
        return True

    def format_briefing(self, briefing: Briefing) -> dict[str, Any]:
        """Format *briefing* as a Block Kit message (ADR-0035).

        No top-level ``text`` is set: Slack's screen-reader guidance is to leave
        it out unless it repeats the whole message.
        """
        articles = stories(briefing)
        blocks = self._heading(one_line(briefing.title, _MAX_HEADER))
        for stake, entries in by_stake(briefing.impacts):
            blocks.append(_section(f"*{slack_text(stake)}*"))
            for entry in entries:
                blocks.extend(_section(text) for text in self._impact_texts(entry))
            blocks.append({"type": "divider"})
        blocks.extend(self._news_blocks(articles))
        checked = [slack_text(p) for p in statement(briefing)]
        footer = self._footer(articles) if articles else "Reported by Daily Scout"
        if briefing.impacts or articles:
            footer = "\n".join([*checked, footer])
        else:
            blocks.extend(_section(p) for p in checked)
        blocks.append(self._context(footer))
        return {"blocks": _fit(blocks)}

    @staticmethod
    def _heading(title: str) -> list[dict]:
        return [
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

    @staticmethod
    def _context(text: str) -> dict:
        return {"type": "context", "elements": [{"type": "mrkdwn", "text": text}]}

    @staticmethod
    def _impact_texts(entry: Entry) -> list[str]:
        """One impact as the text of as few sections as its length allows."""
        lines = [
            f"*{entry.level}* — {slack_text(entry.effect)}",
            f">{slack_text(entry.quote)}" if entry.quote else NO_QUOTE,
            entry.count,
        ]
        for report in entry.reports:
            title, where = slack_text(report.title), slack_text(report.where)
            line = f"• {title}{where}"
            if report.link:
                linked = f"• <{slack_link(report.link)}|{title}>{where}"
                line = linked if len(linked) <= _MAX_SECTION else line
            lines.append(line)
        texts = [lines[0]]
        for line in lines[1:]:
            if len(texts[-1]) + len(line) + 1 <= _MAX_SECTION:
                texts[-1] += "\n" + line
            else:
                texts.append(line)
        return texts

    def _news_blocks(self, articles: list[NewsArticle]) -> list[dict]:
        tech_articles = [a for a in articles if a.category == "Tech"]
        business_articles = [a for a in articles if a.category == "Business"]
        # A category the LLM invented (or none at all) still reaches the
        # reader: the article is delivered and recorded either way, so
        # dropping it here would lose it for good.
        other_articles = [a for a in articles if a.category not in ("Tech", "Business")]

        blocks: list[dict] = []
        if tech_articles:
            blocks.append(_section("*🔧 TECH NEWS*"))
            for idx, article in enumerate(tech_articles, 1):
                blocks.extend(self._article_blocks(idx, article))

        if business_articles:
            blocks.append(_section("*💼 BUSINESS NEWS*"))
            for idx, article in enumerate(business_articles, 1):
                blocks.extend(self._article_blocks(idx, article))

        if other_articles:
            blocks.append(_section("*📰 OTHER NEWS*"))
            for idx, article in enumerate(other_articles, 1):
                blocks.extend(self._article_blocks(idx, article))

        return blocks

    @staticmethod
    def _footer(articles: list[NewsArticle]) -> str:
        # Attributed to Daily Scout, not to a model: the adapter is not told
        # which llm_provider produced the digest, and naming one here wrongly
        # credited Claude for digests that OpenAI, Gemini or LiteLLM wrote.
        story_count = len(articles)
        region_count = len({a.region for a in articles})
        stories = "story" if story_count == 1 else "stories"
        regions = "region" if region_count == 1 else "regions"
        return (
            f"Reported by Daily Scout • {story_count} {stories} "
            f"from {region_count} {regions}"
        )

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


def _section(text: str) -> dict:
    return {"type": "section", "text": {"type": "mrkdwn", "text": text}}


def _fit(blocks: list[dict]) -> list[dict]:
    """*blocks* within Slack's limit: dividers go first, then sections join up."""
    if len(blocks) <= _MAX_BLOCKS:
        return blocks
    fitted: list[dict] = []
    for block in blocks:
        if block["type"] == "divider":
            continue
        if fitted and fitted[-1]["type"] == block["type"] == "section":
            joined = f"{fitted[-1]['text']['text']}\n\n{block['text']['text']}"
            if len(joined) <= _MAX_SECTION:
                fitted[-1] = _section(joined)
                continue
        fitted.append(block)
    return fitted

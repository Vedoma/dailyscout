#!/usr/bin/env python3
"""
Tech/Business News Digest Bot
Fetches articles from regional RSS feeds, filters with LLM, summarizes, and posts to Slack
"""

import os
import sys
import json
import html
import logging
import time
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from typing import Any, Callable, Dict, List, Optional

import feedparser
import requests
from anthropic import Anthropic


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
SLACK_WEBHOOK_URL = os.environ.get("SLACK_WEBHOOK_URL")
_DEFAULT_CONFIG: Dict[str, Any] = {
    "top_n_stories": 10,
    "hours_back": 24,
    "min_relevance_score": 5,
    "batch_size": 5,
    "entries_per_feed": 20,
    "model": "claude-sonnet-4-20250514",
    "retry_max_attempts": 3,
}


def load_config() -> Dict[str, Any]:
    config_path = os.path.join(os.path.dirname(__file__), "config.json")
    if os.path.exists(config_path):
        with open(config_path, "r") as f:
            user_config = json.load(f)
        return {**_DEFAULT_CONFIG, **user_config}
    return _DEFAULT_CONFIG.copy()


class NewsArticle:
    def __init__(
        self,
        title: str,
        link: str,
        description: str,
        published: str,
        source: str,
        region: str,
    ):
        self.title = title
        self.link = link
        self.description = description
        self.published = published
        self.source = source
        self.region = region
        self.relevance_score: int = 0
        self.category: Optional[str] = None
        self.reasoning: Optional[str] = None
        self.summary: Optional[str] = None


# Helpers
class _HTMLStripper(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._parts: List[str] = []

    def handle_data(self, data: str) -> None:
        self._parts.append(data)

    def get_text(self) -> str:
        return "".join(self._parts)


def strip_html(text: str) -> str:
    """Remove HTML tags and decode entities from a string."""
    if not text:
        return text
    stripper = _HTMLStripper()
    stripper.feed(html.unescape(text))
    return stripper.get_text().strip()


def _call_with_retry(
    fn: Callable[[], Any],
    max_attempts: int = 3,
    base_delay: float = 2.0,
) -> Any:
    """Call fn(), retrying on exception with exponential backoff."""
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except Exception as exc:
            if attempt == max_attempts:
                raise
            delay = base_delay * (2 ** (attempt - 1))
            logger.warning(
                "Attempt %d/%d failed (%s). Retrying in %.1fs…",
                attempt,
                max_attempts,
                exc,
                delay,
            )
            time.sleep(delay)


# Feed loading
def load_feed_sources() -> Dict[str, List[Dict]]:
    """Load RSS feed sources from config file."""
    feed_path = os.path.join(os.path.dirname(__file__), "feed.json")
    with open(feed_path, "r") as f:
        return json.load(f)


# Article fetching
def fetch_articles_from_feeds(
    sources: Dict[str, List[Dict]],
    hours_back: int = 24,
    entries_per_feed: int = 20,
) -> List[NewsArticle]:
    """Fetch articles from all RSS feeds, deduplicating by URL and title."""
    articles: List[NewsArticle] = []
    cutoff_time = datetime.now(timezone.utc) - timedelta(hours=hours_back)
    seen_urls: set = set()
    seen_titles: set = set()

    for region, feeds in sources.items():
        logger.info("Fetching from %s sources…", region)

        for feed_config in feeds:
            try:
                logger.info("  - %s", feed_config["name"])
                feed = feedparser.parse(feed_config["url"])

                for entry in feed.entries[:entries_per_feed]:
                    # feedparser.published_parsed is always UTC struct_time
                    pub_date = None
                    if hasattr(entry, "published_parsed") and entry.published_parsed:
                        pub_date = datetime(
                            *entry.published_parsed[:6], tzinfo=timezone.utc
                        )

                    # Skip articles older than cutoff
                    if pub_date and pub_date < cutoff_time:
                        continue

                    # Deduplicate by URL
                    link = entry.get("link", "")
                    if link in seen_urls:
                        continue
                    seen_urls.add(link)

                    # Deduplicate by normalised title
                    title = getattr(entry, "title", "")
                    norm_title = title.lower().strip()
                    if norm_title and norm_title in seen_titles:
                        continue
                    seen_titles.add(norm_title)

                    raw_desc = entry.get("summary", entry.get("description", ""))
                    article = NewsArticle(
                        title=title,
                        link=link,
                        description=strip_html(raw_desc)[:500],
                        published=entry.get("published", "Unknown"),
                        source=feed_config["name"],
                        region=region,
                    )
                    articles.append(article)

            except Exception as e:
                logger.warning("Error fetching %s: %s", feed_config["name"], e)

    logger.info("Total articles fetched: %d", len(articles))
    return articles


# LLM filtering
_FILTER_TOOL: Dict[str, Any] = {
    "name": "score_articles",
    "description": "Return relevance scores and categories for each article.",
    "input_schema": {
        "type": "object",
        "properties": {
            "results": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "article_number": {"type": "integer"},
                        "score": {"type": "integer", "minimum": 0, "maximum": 10},
                        "category": {
                            "type": "string",
                            "enum": ["Tech", "Business", "Skip"],
                        },
                        "reasoning": {"type": "string"},
                    },
                    "required": ["article_number", "score", "category", "reasoning"],
                },
            }
        },
        "required": ["results"],
    },
}

_FILTER_SYSTEM = (
    "You are a news curator for a Polish/European tech ecosystem newsletter. "
    "Score and categorize each article for relevance to European tech professionals. "
    "Consider: startup funding, emerging tech, market shifts, AI/ML, SaaS, fintech, "
    "B2B tools, EU tech policy. "
    "Higher scores for: early signals, European relevance, actionable insights. "
    "Lower scores for: old news, US-only context, celebrity gossip, gaming news."
)


def filter_and_categorize_with_llm(
    articles: List[NewsArticle],
    client: Anthropic,
    config: Dict[str, Any],
) -> List[NewsArticle]:
    """Use Claude to filter and categorize articles using structured tool output."""
    logger.info("Filtering articles with Claude…")

    filtered_articles: List[NewsArticle] = []
    batch_size: int = config.get("batch_size", 5)
    model: str = config.get("model", "claude-sonnet-4-20250514")
    min_score: int = config.get("min_relevance_score", 5)
    max_attempts: int = config.get("retry_max_attempts", 3)

    for i in range(0, len(articles), batch_size):
        batch = articles[i : i + batch_size]

        articles_text = "\n\n".join(
            f"Article {idx}:\nTitle: {article.title}\n"
            f"Source: {article.source} ({article.region})\n"
            f"Description: {article.description}"
            for idx, article in enumerate(batch, 1)
        )

        prompt = (
            "Analyze these tech/business articles and call the score_articles tool "
            "with relevance scores and categories.\n\n"
            f"{articles_text}"
        )

        try:

            def _make_call(p=prompt, m=model):
                return client.messages.create(
                    model=m,
                    max_tokens=2000,
                    system=_FILTER_SYSTEM,
                    tools=[_FILTER_TOOL],
                    tool_choice={"type": "tool", "name": "score_articles"},
                    messages=[{"role": "user", "content": p}],
                )

            response = _call_with_retry(_make_call, max_attempts=max_attempts)

            # Extract tool_use block
            tool_input = None
            for block in response.content:
                if block.type == "tool_use" and block.name == "score_articles":
                    tool_input = block.input
                    break

            if not tool_input:
                logger.error(
                    "No tool_use block in response for batch at index %d — skipping", i
                )
                continue

            for score_data in tool_input.get("results", []):
                idx = score_data["article_number"] - 1
                if idx < len(batch):
                    batch[idx].relevance_score = score_data["score"]
                    batch[idx].category = score_data["category"]
                    batch[idx].reasoning = score_data["reasoning"]

                    if (
                        score_data["category"] != "Skip"
                        and score_data["score"] >= min_score
                    ):
                        filtered_articles.append(batch[idx])

            time.sleep(1)

        except Exception as e:
            # On API failure, skip the batch entirely — don't pollute the digest
            logger.error(
                "LLM filtering failed for batch at index %d: %s — skipping batch",
                i,
                e,
            )

    filtered_articles.sort(key=lambda x: x.relevance_score, reverse=True)
    top_n: int = config.get("top_n_stories", 10)
    logger.info("Filtered to %d relevant articles", len(filtered_articles))
    return filtered_articles[:top_n]


# LLM summarization
_SUMMARIZE_TOOL: Dict[str, Any] = {
    "name": "summarize_articles",
    "description": "Return 2-3 sentence summaries for each article.",
    "input_schema": {
        "type": "object",
        "properties": {
            "summaries": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "article_number": {"type": "integer"},
                        "summary": {"type": "string"},
                    },
                    "required": ["article_number", "summary"],
                },
            }
        },
        "required": ["summaries"],
    },
}

_SUMMARIZE_SYSTEM = (
    "You are a senior tech journalist writing for busy European tech/business professionals. "
    "Write 2-3 sentence summaries that answer: What happened? Why does it matter? Key takeaway? "
    "Be concise and factual. No fluff or marketing language."
)


def generate_summaries_with_llm(
    articles: List[NewsArticle],
    client: Anthropic,
    config: Dict[str, Any],
) -> List[NewsArticle]:
    """Generate 2-3 sentence summaries for all articles in a single batched call."""
    logger.info("Generating summaries with Claude…")

    model: str = config.get("model", "claude-sonnet-4-20250514")
    max_attempts: int = config.get("retry_max_attempts", 3)

    articles_text = "\n\n".join(
        f"Article {idx}:\nTitle: {article.title}\n"
        f"Source: {article.source}\nDescription: {article.description}"
        for idx, article in enumerate(articles, 1)
    )

    prompt = (
        "Summarize each article in 2-3 clear, informative sentences. "
        "Call the summarize_articles tool with all summaries.\n\n"
        f"{articles_text}"
    )

    try:

        def _make_call(p=prompt, m=model):
            return client.messages.create(
                model=m,
                max_tokens=3000,
                system=_SUMMARIZE_SYSTEM,
                tools=[_SUMMARIZE_TOOL],
                tool_choice={"type": "tool", "name": "summarize_articles"},
                messages=[{"role": "user", "content": p}],
            )

        response = _call_with_retry(_make_call, max_attempts=max_attempts)

        tool_input = None
        for block in response.content:
            if block.type == "tool_use" and block.name == "summarize_articles":
                tool_input = block.input
                break

        if tool_input:
            for summary_data in tool_input.get("summaries", []):
                idx = summary_data["article_number"] - 1
                if idx < len(articles):
                    articles[idx].summary = summary_data["summary"]
        else:
            logger.error(
                "No tool_use block in summarization response — falling back to descriptions"
            )

    except Exception as e:
        logger.error("Batch summarization failed: %s — falling back to descriptions", e)

    # Ensure every article has a summary (fallback to truncated description)
    for article in articles:
        if not article.summary:
            article.summary = (article.description or "")[:200] + "…"

    logger.info("Summaries generated")
    return articles


# Slack formatting & posting
def format_slack_message(articles: List[NewsArticle]) -> Dict:
    """Format articles as a Slack Block Kit message."""
    tech_articles = [a for a in articles if a.category == "Tech"]
    business_articles = [a for a in articles if a.category == "Business"]

    blocks: List[Dict] = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f"Daily Tech & Business Digest - {datetime.now().strftime('%B %d, %Y')}",
                "emoji": True,
            },
        },
        {"type": "divider"},
    ]

    if tech_articles:
        blocks.append(
            {"type": "section", "text": {"type": "mrkdwn", "text": "*🔧 TECH NEWS*"}}
        )
        for idx, article in enumerate(tech_articles, 1):
            region_emoji = {"APAC": "🌏", "EMEA": "🌍", "US/NORAM": "🌎"}.get(
                article.region, "🌐"
            )
            blocks.append(
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": (
                            f"*{idx}. {article.title}*\n{article.summary}\n\n"
                            f"_{region_emoji} {article.source} • Score: {article.relevance_score}/10_\n"
                            f"<{article.link}|Read more →>"
                        ),
                    },
                }
            )
            blocks.append({"type": "divider"})

    if business_articles:
        blocks.append(
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": "*💼 BUSINESS NEWS*"},
            }
        )
        for idx, article in enumerate(business_articles, 1):
            region_emoji = {"APAC": "🌏", "EMEA": "🌍", "US/NORAM": "🌎"}.get(
                article.region, "🌐"
            )
            blocks.append(
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": (
                            f"*{idx}. {article.title}*\n{article.summary}\n\n"
                            f"_{region_emoji} {article.source} • Score: {article.relevance_score}/10_\n"
                            f"<{article.link}|Read more →>"
                        ),
                    },
                }
            )
            blocks.append({"type": "divider"})

    blocks.append(
        {
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": (
                        f"🤖 Curated by Claude • {len(articles)} stories from "
                        f"{len(set(a.region for a in articles))} regions"
                    ),
                }
            ],
        }
    )

    return {"blocks": blocks}


def post_to_slack(message: Dict) -> bool:
    """Post formatted message to Slack. Returns True on success."""
    logger.info("Posting to Slack…")

    try:
        response = requests.post(
            SLACK_WEBHOOK_URL,
            json=message,
            headers={"Content-Type": "application/json"},
        )

        if response.status_code == 200:
            logger.info("Successfully posted to Slack!")
            return True
        else:
            logger.error(
                "Error posting to Slack: %s — %s", response.status_code, response.text
            )
            return False

    except Exception as e:
        logger.error("Error posting to Slack: %s", e)
        return False


# Entry point
def main() -> int:
    """Main execution flow. Returns 0 on success, 1 on failure."""
    logger.info("Starting Tech/Business News Digest Bot")
    logger.info(
        "Run time: %s UTC", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    )

    if not ANTHROPIC_API_KEY:
        logger.error("ANTHROPIC_API_KEY not set")
        return 1

    if not SLACK_WEBHOOK_URL:
        logger.error("SLACK_WEBHOOK_URL not set")
        return 1

    config = load_config()
    client = Anthropic(api_key=ANTHROPIC_API_KEY)

    sources = load_feed_sources()
    articles = fetch_articles_from_feeds(
        sources,
        hours_back=config.get("hours_back", 24),
        entries_per_feed=config.get("entries_per_feed", 20),
    )

    if not articles:
        logger.warning("No articles found. Exiting.")
        return 1

    filtered_articles = filter_and_categorize_with_llm(articles, client, config)

    if not filtered_articles:
        logger.warning("No relevant articles after filtering. Exiting.")
        return 1

    summarized_articles = generate_summaries_with_llm(filtered_articles, client, config)
    slack_message = format_slack_message(summarized_articles)

    if not post_to_slack(slack_message):
        return 1

    logger.info("Done!")
    return 0


if __name__ == "__main__":
    sys.exit(main())

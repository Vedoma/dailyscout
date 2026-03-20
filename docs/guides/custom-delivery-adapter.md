# Custom Delivery Adapter

This guide walks through building a custom delivery adapter so you can send Daily Scout digests to any messaging platform.

## Overview

After the LLM pipeline scores and summarizes articles, the pipeline calls a `DeliveryAdapter` to format and post the final digest. The adapter is a two-method interface: one method that turns a list of `NewsArticle` objects into a platform-specific payload, and one that posts that payload.

The built-in adapters (`SlackAdapter`, `TeamsAdapter`, `GoogleChatAdapter`, `EmailAdapter`) all follow the same pattern. Adding a new platform means:

1. Implementing the `DeliveryAdapter` ABC.
2. Registering the new adapter in `pipeline.py`.
3. Adding config and environment variable conventions.

---

## The `DeliveryAdapter` Interface

```python title="src/dailyscout/delivery/base.py"
from abc import ABC, abstractmethod
from typing import Any

from ..models import NewsArticle


class DeliveryAdapter(ABC):
    """Interface that all delivery adapters must implement."""

    @abstractmethod
    def format_message(self, articles: list[NewsArticle]) -> Any:
        """Format articles into a platform-specific message payload."""
        ...

    @abstractmethod
    def deliver(self, message: Any) -> bool:
        """Send the formatted message.

        Returns True on success, False on failure.
        """
        ...
```

The return type of `format_message` is `Any` intentionally: Slack wants a `dict` with Block Kit JSON, while an email adapter might produce a `MIMEMultipart` object, and another platform might want a plain string. The only contract is that the object you return from `format_message` is the same type that `deliver` expects to receive.

---

## Reference: `SlackAdapter`

The `SlackAdapter` in `src/dailyscout/delivery/slack.py` is the canonical example. Key points to observe:

- Constructor takes a single `webhook_url: str` read from an environment variable — secrets never live in config files.
- `format_message` returns a `dict[str, Any]` containing Slack Block Kit JSON.
- `deliver` makes one HTTP POST with `requests.post`, catches all exceptions, and returns a `bool`.
- Logging uses `logger.error` on failure — never `raise`.

---

## Step-by-step: Building a `DiscordAdapter`

### Step 1 — Create the file

```
src/dailyscout/delivery/discord.py
```

### Step 2 — Implement the class

Discord webhooks accept a JSON payload with a `content` field (plain text) or `embeds` (rich embeds). This example uses embeds for a polished layout.

```python title="src/dailyscout/delivery/discord.py"
"""Discord delivery adapter using Incoming Webhooks."""

import logging
from datetime import datetime
from typing import Any

import requests

from ..models import NewsArticle
from .base import DeliveryAdapter

logger = logging.getLogger(__name__)

_CATEGORY_COLOR: dict[str, int] = {
    "Tech": 0x5865F2,      # Discord blurple
    "Business": 0x57F287,  # green
}


class DiscordAdapter(DeliveryAdapter):
    """Deliver digests to Discord via an Incoming Webhook URL."""

    def __init__(self, webhook_url: str) -> None:
        self._webhook_url = webhook_url

    # ------------------------------------------------------------------
    # format_message
    # ------------------------------------------------------------------

    def format_message(self, articles: list[NewsArticle]) -> dict[str, Any]:
        """Format articles as a Discord webhook payload with embeds."""
        date_str = datetime.now().strftime("%B %d, %Y")
        embeds: list[dict[str, Any]] = []

        for article in articles:
            color = _CATEGORY_COLOR.get(article.category or "", 0x99AAB5)
            embed: dict[str, Any] = {
                "title": article.title,
                "url": article.link,
                "description": article.summary or article.description[:200],
                "color": color,
                "footer": {
                    "text": (
                        f"{article.category} • {article.source} "
                        f"({article.region}) • Score: {article.relevance_score}/10"
                    )
                },
            }
            embeds.append(embed)

        return {
            "username": "Daily Scout",
            "content": f"**Daily Tech & Business Digest — {date_str}**",
            "embeds": embeds[:10],  # Discord caps at 10 embeds per message
        }

    # ------------------------------------------------------------------
    # deliver
    # ------------------------------------------------------------------

    def deliver(self, message: dict[str, Any]) -> bool:
        """Post formatted message to Discord. Returns True on success."""
        logger.info("Posting to Discord…")
        try:
            response = requests.post(
                self._webhook_url,
                json=message,
                headers={"Content-Type": "application/json"},
            )
            # Discord returns 204 No Content on success
            if response.status_code in (200, 204):
                logger.info("Successfully posted to Discord!")
                return True
            logger.error(
                "Error posting to Discord: %s — %s",
                response.status_code,
                response.text,
            )
            return False
        except Exception as e:
            logger.error("Error posting to Discord: %s", e)
            return False
```

!!! warning "Discord embed limits"
    Discord allows a maximum of **10 embeds per webhook message**. The example above truncates with `embeds[:10]`. If you regularly receive more than 10 stories, consider splitting into multiple messages or using a text-only format.

### Step 3 — Handle the success status code correctly

Different platforms use different HTTP success codes. Slack returns `200 OK` with body `ok`. Discord returns `204 No Content` with an empty body. Always check the platform documentation and test with a real webhook before considering the adapter production-ready.

---

## Registration

### Step 4 — Add the platform to `pipeline.py`

Open `src/dailyscout/pipeline.py` and add an `if` branch inside `_build_delivery_adapter()` **before** the default `slack` fallback:

```python title="src/dailyscout/pipeline.py (excerpt)"
def _build_delivery_adapter(config: dict) -> DeliveryAdapter | None:
    """Instantiate the delivery adapter requested in config["delivery_platform"]."""
    platform = config.get("delivery_platform", "slack")

    # ... existing platforms ...

    if platform == "discord":                              # (1) add this block
        webhook_url = os.environ.get("DISCORD_WEBHOOK_URL")
        if not webhook_url:
            logger.error("DISCORD_WEBHOOK_URL not set")
            return None
        from .delivery.discord import DiscordAdapter
        return DiscordAdapter(webhook_url=webhook_url)

    # default: slack
    webhook_url = os.environ.get("SLACK_WEBHOOK_URL")
    ...
```

---

## Configuration and Environment Variables

### Convention: secrets in environment variables, platform name in config

Following the pattern of all built-in adapters:

- **Platform selection** goes in `config.json` under the `delivery_platform` key.
- **Secrets** (webhook URLs, API tokens) are always read from environment variables.

```json title="config.json"
{
  "delivery_platform": "discord"
}
```

```bash
export DISCORD_WEBHOOK_URL="https://discord.com/api/webhooks/your-webhook-id/your-token"
```

!!! warning "Never commit secrets"
    Webhook URLs are secrets. Add them to your `.env` file (which is `.gitignore`'d) or inject them as CI/CD secrets. Use `config.example.json` to document the key names without actual values.

### Naming convention for environment variables

Follow the pattern used by built-in adapters:

| Platform | Environment variable |
|---|---|
| Slack | `SLACK_WEBHOOK_URL` |
| Teams | `TEAMS_WEBHOOK_URL` |
| Google Chat | `GOOGLE_CHAT_WEBHOOK_URL` |
| Discord (new) | `DISCORD_WEBHOOK_URL` |

Use `<PLATFORM>_WEBHOOK_URL` for webhook-based adapters and `<PLATFORM>_API_KEY` for token-based ones.

---

## Testing

### Fixtures

```python title="tests/delivery/test_discord_adapter.py"
import pytest
from unittest.mock import MagicMock, patch

from dailyscout.delivery.discord import DiscordAdapter
from dailyscout.models import NewsArticle


@pytest.fixture
def articles():
    return [
        NewsArticle(
            title="EU AI Act enters into force",
            link="https://example.com/eu-ai-act",
            description="The EU AI Act introduces binding rules for high-risk AI systems.",
            published="2025-01-01",
            source="TechCrunch",
            region="EMEA",
            relevance_score=8,
            category="Tech",
            summary="The EU AI Act is now law, introducing binding rules for high-risk AI.",
        ),
    ]
```

### Test `format_message`

```python
def test_format_message_returns_valid_payload(articles):
    adapter = DiscordAdapter(webhook_url="https://discord.com/api/webhooks/test")
    payload = adapter.format_message(articles)

    assert "embeds" in payload
    assert len(payload["embeds"]) == 1
    embed = payload["embeds"][0]
    assert embed["title"] == "EU AI Act enters into force"
    assert embed["url"] == "https://example.com/eu-ai-act"
    assert "Tech" in embed["footer"]["text"]


def test_format_message_caps_at_ten_embeds():
    many_articles = [
        NewsArticle(
            title=f"Article {i}",
            link=f"https://example.com/{i}",
            description="desc",
            published="2025-01-01",
            source="Source",
            region="EMEA",
            relevance_score=7,
            category="Tech",
            summary="Summary.",
        )
        for i in range(15)
    ]
    adapter = DiscordAdapter(webhook_url="https://discord.com/api/webhooks/test")
    payload = adapter.format_message(many_articles)
    assert len(payload["embeds"]) == 10
```

### Test `deliver`

```python
def test_deliver_returns_true_on_204(articles):
    mock_response = MagicMock()
    mock_response.status_code = 204

    with patch("dailyscout.delivery.discord.requests.post", return_value=mock_response):
        adapter = DiscordAdapter(webhook_url="https://discord.com/api/webhooks/test")
        payload = adapter.format_message(articles)
        result = adapter.deliver(payload)

    assert result is True


def test_deliver_returns_false_on_http_error(articles):
    mock_response = MagicMock()
    mock_response.status_code = 400
    mock_response.text = "Bad Request"

    with patch("dailyscout.delivery.discord.requests.post", return_value=mock_response):
        adapter = DiscordAdapter(webhook_url="https://discord.com/api/webhooks/test")
        payload = adapter.format_message(articles)
        result = adapter.deliver(payload)

    assert result is False


def test_deliver_returns_false_on_exception(articles):
    with patch(
        "dailyscout.delivery.discord.requests.post",
        side_effect=ConnectionError("Network unreachable"),
    ):
        adapter = DiscordAdapter(webhook_url="https://discord.com/api/webhooks/test")
        payload = adapter.format_message(articles)
        result = adapter.deliver(payload)

    assert result is False
```

!!! tip "Test both success and error paths"
    Always write tests that verify `deliver` returns `False` for HTTP errors **and** for network exceptions. The pipeline checks the return value to decide whether to exit with a non-zero status code.

---

## Checklist

- [ ] `format_message` returns a serializable payload matching the platform's API schema
- [ ] `deliver` catches all exceptions and returns `bool` (never `raise`)
- [ ] Secrets are read from environment variables, not from the `config` argument
- [ ] Platform string added to `_build_delivery_adapter()` in `pipeline.py`
- [ ] Unit tests cover: successful delivery (correct status code), HTTP error, network exception
- [ ] `uv run ruff check src/` passes

# Custom Delivery Adapter

This guide walks through building a custom delivery adapter so you can send Daily Scout digests to any messaging platform. The adapter lives in **its own package** and is selected by name in `config.json`; you do not edit Daily Scout itself.

## Overview

<figure class="ds-figure" markdown="span">
  [![The pipeline names no adapter: it asks four registries, for sources, language models, delivery and stores, by the names in your configuration; your package adds a name through an entry point](../assets/diagrams/adapters.svg#only-light)](../assets/diagrams/adapters.svg)
  [![The pipeline names no adapter: it asks four registries, for sources, language models, delivery and stores, by the names in your configuration; your package adds a name through an entry point](../assets/diagrams/adapters-dark.svg#only-dark)](../assets/diagrams/adapters-dark.svg)
</figure>

After the LLM pipeline scores and summarizes articles, the pipeline calls a `DeliveryAdapter` to format and post the final digest. The adapter is a two-method interface: one method that turns a list of `NewsArticle` objects into a platform-specific payload, and one that posts that payload.

The built-in adapters (`slack`, `teams`, `googlechat`, `email`) all follow the same pattern. Adding a platform means:

1. Implementing the `DeliveryAdapter` ABC, including `from_env()` to read its secret.
2. Registering it under a name through the `dailyscout.delivery` entry point, in your package's `pyproject.toml`.
3. Setting `"delivery_platform": "<name>"` in `config.json`.

---

## The `DeliveryAdapter` Interface

```python title="src/dailyscout/delivery/base.py"
from abc import ABC, abstractmethod
from typing import Any

from ..models import NewsArticle


class DeliveryAdapter(ABC):
    """Interface that all delivery adapters must implement."""

    @classmethod
    def from_env(cls) -> "DeliveryAdapter":
        """Construct the adapter from the environment.

        Override it to read your webhook or token and raise
        MissingCredentialError, naming the variable, when it is absent.
        """
        return cls()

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

- `from_env()` reads `SLACK_WEBHOOK_URL` and passes it to the constructor — secrets never live in config files.
- `format_message` returns a `dict[str, Any]` containing Slack Block Kit JSON.
- `deliver` makes one HTTP POST with `requests.post` and a 30-second timeout, catches all exceptions, and returns a `bool`.
- Every article it is given appears in the message, each with its link — articles in an unexpected category go in a final *Other* section.
- Logging uses `logger.error` on failure — never `raise`. It names the kind of error and leaves out its text: `requests` puts the whole webhook address, which is the secret, in every connection error.

---

## Step-by-step: Building a `DiscordAdapter`

### Step 1 — A package of its own

```
dailyscout-discord/
├── pyproject.toml
├── src/dailyscout_discord/__init__.py
└── tests/test_discord.py
```

### Step 2 — Implement the class

Discord webhooks accept a JSON payload with a `content` field (plain text) or `embeds` (rich embeds). This example uses embeds for a polished layout.

```python title="src/dailyscout_discord/__init__.py"
"""Discord delivery adapter for Daily Scout, using Incoming Webhooks."""

import logging
from datetime import datetime
from typing import Any

import requests

from dailyscout.delivery.base import DeliveryAdapter
from dailyscout.models import NewsArticle
from dailyscout.plugins import require_env

logger = logging.getLogger(__name__)

_CATEGORY_COLOR: dict[str, int] = {
    "Tech": 0x5865F2,      # Discord blurple
    "Business": 0x57F287,  # green
}


class DiscordAdapter(DeliveryAdapter):
    """Deliver digests to Discord via an Incoming Webhook URL."""

    @classmethod
    def from_env(cls) -> "DiscordAdapter":
        # Raises MissingCredentialError naming the variable when it is unset.
        return cls(webhook_url=require_env("DISCORD_WEBHOOK_URL", "Discord"))

    def __init__(self, webhook_url: str) -> None:
        self._webhook_url = webhook_url

    # ------------------------------------------------------------------
    # format_message
    # ------------------------------------------------------------------

    def format_message(self, articles: list[NewsArticle]) -> dict[str, Any]:
        """Format articles as a Discord webhook payload with embeds."""
        today = datetime.now()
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
            "content": f"**Daily Scout digest — {today.day} {today:%B %Y}**",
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
                timeout=30,  # a run must never hang on delivery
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
            # Only the kind of error: its text holds the webhook's address.
            logger.error("Error posting to Discord: %s", type(e).__name__)
            return False
```

!!! warning "Discord embed limits"
    Discord allows a maximum of **10 embeds per webhook message**, and the example truncates with `embeds[:10]`. That is fine with the default `top_n_stories` of 10, but Daily Scout's own adapters render **every** article they are given; if you raise `top_n_stories` above 10, split the digest across several messages rather than dropping stories.

### Step 3 — Handle the success status code correctly

Different platforms use different HTTP success codes. Slack returns `200 OK` with body `ok`. Discord returns `204 No Content` with an empty body. Always check the platform documentation and test with a real webhook before considering the adapter production-ready.

---

## Registration

### Step 4 — Register it under a name

Declare an entry point in the `dailyscout.delivery` group:

```toml title="pyproject.toml"
[project]
name = "dailyscout-discord"
version = "0.1.0"
dependencies = ["dailyscout", "requests"]

[project.entry-points."dailyscout.delivery"]
discord = "dailyscout_discord:DiscordAdapter"
```

Install it next to Daily Scout (`pip install -e ./dailyscout-discord`). The registry discovers it on first lookup, so `"delivery_platform": "discord"` now selects it; `pipeline.py` never names an adapter. A name that collides with a built-in is refused, and an unknown name fails with the list of registered platforms. `dailyscout check` confirms the name resolves; your `from_env()` is what reports a missing webhook, by name, when a run starts.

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

from dailyscout_discord import DiscordAdapter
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

    with patch("dailyscout_discord.requests.post", return_value=mock_response):
        adapter = DiscordAdapter(webhook_url="https://discord.com/api/webhooks/test")
        payload = adapter.format_message(articles)
        result = adapter.deliver(payload)

    assert result is True


def test_deliver_returns_false_on_http_error(articles):
    mock_response = MagicMock()
    mock_response.status_code = 400
    mock_response.text = "Bad Request"

    with patch("dailyscout_discord.requests.post", return_value=mock_response):
        adapter = DiscordAdapter(webhook_url="https://discord.com/api/webhooks/test")
        payload = adapter.format_message(articles)
        result = adapter.deliver(payload)

    assert result is False


def test_deliver_returns_false_on_exception(articles):
    with patch(
        "dailyscout_discord.requests.post",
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

## Optional: impacts and alerts

When a reader sets [`stakes`](../reference/configuration.md), Daily Scout has more to say than a list of articles. It then calls two more methods, which you can implement when you want your adapter to work with stakes:

```python
from dailyscout.models import Briefing

def supports_briefing(self) -> bool:
    return True

def format_briefing(self, briefing: Briefing) -> dict[str, Any]:
    lines = [f"**{escape(briefing.title)}**"]
    for impact in briefing.impacts:
        level = "Direct impact" if impact.level == "direct" else "Possible impact"
        lines.append(f"**{escape(impact.stake)}** · {level}: {escape(impact.effect)}")
        if impact.confirmed and impact.quote:
            lines.append(f"“{escape(impact.quote)}”")
        else:
            lines.append("Unconfirmed: no sentence in the articles supports this.")
        lines += [f"- {escape(a.title)}: {a.link}" for a in impact.articles]
    lines += [f"- {escape(a.title)}: {a.link}" for a in briefing.articles]
    lines.append(escape(briefing.coverage))
    return {"content": "\n".join(lines)}
```

`escape` stands for your platform's own escaping: an article's title or a quote must not be able to add a link, a mention or a line of its own. A `Briefing` is an alert (only impacts), a digest (impacts and articles) or a quiet note (only `coverage`, the statement of what was checked), so any of its lists can be empty.

- **Show every impact**, with its level in words and a link to each article. An impact counts as told once `deliver` returns `True`.
- **Never show an unconfirmed quote.** Daily Scout did not find it in the article.
- **Keep to your platform's size limits.** An impact stays untold until its message is accepted, so a message that is too long would be refused again on the next run.

Without stakes, neither method is called.

---

## Checklist

- [ ] `format_message` returns a serializable payload matching the platform's API schema
- [ ] `deliver` catches all exceptions and returns `bool` (never `raise`)
- [ ] Every article passed to `format_message` appears in the payload, with its link
- [ ] Every HTTP call has a timeout
- [ ] Secrets are read in `from_env()`, from environment variables, raising `MissingCredentialError` (via `require_env`) when absent — never from the `config` argument
- [ ] Registered in the `dailyscout.delivery` entry-point group under a name that is not a built-in
- [ ] Unit tests cover: successful delivery (correct status code), HTTP error, network exception
- [ ] `uv run ruff check src/` passes

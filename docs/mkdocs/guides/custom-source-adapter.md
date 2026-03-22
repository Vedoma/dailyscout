# Custom Source Adapter

This guide walks through building a custom source adapter so you can pull articles into the Daily Scout pipeline from any data source — APIs, web scraping, databases, or custom feeds.

## Overview

The pipeline's first step is fetching raw articles. Currently this is handled by `RSSSource`, which reads a collection of RSS feeds defined in a JSON file. You can replace or augment this with any adapter that implements the `SourceAdapter` interface.

!!! warning "Current limitation: no source factory"
    Unlike LLM and delivery adapters, the pipeline **hardcodes** `RSSSource()` in `pipeline.py`. There is no `_build_source_adapter()` factory yet. To use a custom source adapter today, you must modify `pipeline.py` directly. A plugin-based source factory is planned for a future release.

---

## The `SourceAdapter` Interface

```python title="src/dailyscout/sources/base.py"
from abc import ABC, abstractmethod
from typing import Any

from ..models import NewsArticle


class SourceAdapter(ABC):
    """Interface that all source adapters must implement."""

    @abstractmethod
    def fetch(self, config: dict[str, Any]) -> list[NewsArticle]:
        """Fetch articles from this source.

        Returns a de-duplicated list of articles newer than the configured
        ``hours_back`` window.
        """
        ...
```

The `fetch` method receives the full runtime `config` dict. At minimum, adapters should respect `config["hours_back"]` (default `24`) to filter out stale articles.

---

## The `NewsArticle` Dataclass

Understanding which fields a source adapter is responsible for — and which are filled later by the LLM — is critical.

```python title="src/dailyscout/models.py"
@dataclass
class NewsArticle:
    title: str           # required — article headline
    link: str            # required — canonical URL
    description: str     # required — short extract or lede
    published: str       # required — publication date/time string
    source: str          # required — feed or site name
    region: str          # required — geographic region ("EMEA", "APAC", "US/NORAM", etc.)

    # Populated later by the LLM pipeline — leave at defaults
    relevance_score: int = 0
    category: Optional[str] = None   # "Tech" | "Business" | "Skip"
    reasoning: Optional[str] = None  # LLM's rationale for the score
    summary: Optional[str] = None    # 2-3 sentence summary
```

### Fields the source adapter **must** populate

| Field | Notes |
|---|---|
| `title` | The article headline. Keep it unmodified. |
| `link` | The canonical URL. Used for deduplication — must be unique. |
| `description` | A short extract. Strip HTML tags. Truncate to ~500 characters. |
| `published` | Date string from the source (any format is fine — it is not parsed by the pipeline). |
| `source` | Human-readable feed or site name (e.g. `"Hacker News"`, `"Reuters"`). |
| `region` | Geographic region tag. The Slack adapter uses this for emoji flags. Use consistent values across your source (e.g. `"EMEA"`, `"APAC"`, `"US/NORAM"`, `"Global"`). |

### Fields populated later by the LLM

Leave `relevance_score`, `category`, `reasoning`, and `summary` at their default values. The `filter_and_categorize` and `generate_summaries` pipeline steps fill them in.

---

## Step-by-step: Building a `HackerNewsAdapter`

The Hacker News Algolia API (`https://hn.algolia.com/api/v1/`) returns the top stories in JSON with no authentication required. This makes it an ideal example.

### Step 1 — Create the file

```
src/dailyscout/sources/hackernews.py
```

### Step 2 — Implement the class

```python title="src/dailyscout/sources/hackernews.py"
"""Hacker News source adapter using the Algolia API."""

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from ..helpers import strip_html
from ..models import NewsArticle
from .base import SourceAdapter

logger = logging.getLogger(__name__)

_ALGOLIA_URL = "https://hn.algolia.com/api/v1/search"


class HackerNewsAdapter(SourceAdapter):
    """Fetch top Hacker News stories via the Algolia HN Search API."""

    def fetch(self, config: dict[str, Any]) -> list[NewsArticle]:
        """Fetch recent top HN stories.

        Respects ``hours_back`` and deduplicates by URL.
        """
        hours_back: int = config.get("hours_back", 24)
        max_results: int = config.get("entries_per_feed", 30)

        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours_back)
        cutoff_ts = int(cutoff.timestamp())

        params = {
            "tags": "story",
            "numericFilters": f"created_at_i>{cutoff_ts},points>50",
            "hitsPerPage": max_results,
        }

        articles: list[NewsArticle] = []
        seen_urls: set[str] = set()

        try:
            response = requests.get(_ALGOLIA_URL, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
        except Exception as e:
            logger.error("Failed to fetch Hacker News stories: %s", e)
            return articles

        for hit in data.get("hits", []):
            url = hit.get("url", "")

            # Some HN posts are "Ask HN" or "Show HN" with no external URL
            if not url:
                object_id = hit.get("objectID", "")
                url = f"https://news.ycombinator.com/item?id={object_id}"

            if url in seen_urls:
                continue
            seen_urls.add(url)

            title = hit.get("title", "")
            raw_desc = hit.get("story_text") or hit.get("comment_text") or ""
            description = strip_html(raw_desc)[:500] if raw_desc else title

            created_at = hit.get("created_at", "")

            articles.append(
                NewsArticle(
                    title=title,
                    link=url,
                    description=description,
                    published=created_at,
                    source="Hacker News",
                    region="Global",
                )
            )

        logger.info("Fetched %d articles from Hacker News", len(articles))
        return articles
```

!!! note "Ask HN and Show HN posts"
    Posts without an external URL (Ask HN, Show HN, polls) return a `None` URL from the Algolia API. The example above falls back to the HN item URL so these articles can still appear in the digest.

### Step 3 — Deduplication

The `RSSSource` deduplicates by both URL and normalized title. For `HackerNewsAdapter`, URL deduplication is sufficient because HN enforces unique story submissions. If your source could have the same URL under different titles (e.g. aggregators), add title-based deduplication:

```python
seen_titles: set[str] = set()

norm_title = title.lower().strip()
if norm_title and norm_title in seen_titles:
    continue
seen_titles.add(norm_title)
```

---

## Registration

### Step 4 — Modify `pipeline.py` to use your adapter

Because there is no source factory yet, open `src/dailyscout/pipeline.py` and replace or extend the hardcoded source instantiation:

```python title="src/dailyscout/pipeline.py (excerpt)"
# Current hardcoded source:
source = RSSSource()

# Replace with your adapter:
from .sources.hackernews import HackerNewsAdapter
source = HackerNewsAdapter()
```

Or, if you want to use **both** sources simultaneously, you can compose them:

```python title="src/dailyscout/pipeline.py (excerpt)"
from .sources.hackernews import HackerNewsAdapter

rss_source = RSSSource()
hn_source = HackerNewsAdapter()

rss_articles = rss_source.fetch(config)
hn_articles = hn_source.fetch(config)

# Simple merge — deduplication across sources by URL
seen_urls: set[str] = set()
articles: list[NewsArticle] = []
for article in rss_articles + hn_articles:
    if article.link not in seen_urls:
        seen_urls.add(article.link)
        articles.append(article)
```

!!! note "Future: source factory"
    A `_build_source_adapter()` factory function (mirroring the LLM and delivery factories) is planned for a future release. Once merged, you will be able to select your source adapter in `config.json` with `"source": "hackernews"` instead of editing `pipeline.py`. Watch the GitHub issue tracker for updates.

---

## Configuration

Since there is no source factory yet, config keys for source adapters are adapter-specific and read directly inside the `fetch` method. The standard keys (which your adapter should respect for consistency) are:

| Config key | Type | Default | Notes |
|---|---|---|---|
| `hours_back` | int | `24` | Exclude articles older than this many hours |
| `entries_per_feed` | int | `20` | Maximum articles to fetch per feed/query |

```json title="config.json"
{
  "hours_back": 24,
  "entries_per_feed": 30
}
```

---

## Testing

### Fixtures

```python title="tests/sources/test_hackernews_adapter.py"
import pytest
from unittest.mock import MagicMock, patch

from dailyscout.sources.hackernews import HackerNewsAdapter


@pytest.fixture
def config():
    return {"hours_back": 24, "entries_per_feed": 10}


@pytest.fixture
def algolia_response():
    return {
        "hits": [
            {
                "objectID": "12345",
                "title": "Mistral releases new open-weight model",
                "url": "https://mistral.ai/news/new-model",
                "story_text": None,
                "created_at": "2025-01-01T10:00:00.000Z",
                "points": 250,
            },
            {
                "objectID": "67890",
                "title": "Ask HN: What tools do you use for local LLMs?",
                "url": None,  # Ask HN post — no external URL
                "story_text": "I have been experimenting with Ollama and LM Studio...",
                "created_at": "2025-01-01T09:00:00.000Z",
                "points": 120,
            },
        ]
    }
```

### Test successful fetch

```python
def test_fetch_returns_articles(config, algolia_response):
    mock_response = MagicMock()
    mock_response.json.return_value = algolia_response
    mock_response.raise_for_status.return_value = None

    with patch("dailyscout.sources.hackernews.requests.get", return_value=mock_response):
        adapter = HackerNewsAdapter()
        articles = adapter.fetch(config)

    assert len(articles) == 2
    assert articles[0].title == "Mistral releases new open-weight model"
    assert articles[0].link == "https://mistral.ai/news/new-model"
    assert articles[0].source == "Hacker News"
    assert articles[0].region == "Global"
```

### Test Ask HN fallback URL

```python
def test_fetch_uses_hn_url_for_posts_without_external_link(config, algolia_response):
    mock_response = MagicMock()
    mock_response.json.return_value = algolia_response
    mock_response.raise_for_status.return_value = None

    with patch("dailyscout.sources.hackernews.requests.get", return_value=mock_response):
        adapter = HackerNewsAdapter()
        articles = adapter.fetch(config)

    ask_hn = next(a for a in articles if "Ask HN" in a.title)
    assert ask_hn.link == "https://news.ycombinator.com/item?id=67890"
```

### Test fields populated correctly

```python
def test_fetch_populates_required_fields(config, algolia_response):
    mock_response = MagicMock()
    mock_response.json.return_value = algolia_response
    mock_response.raise_for_status.return_value = None

    with patch("dailyscout.sources.hackernews.requests.get", return_value=mock_response):
        adapter = HackerNewsAdapter()
        articles = adapter.fetch(config)

    for article in articles:
        # Fields the source must populate
        assert article.title
        assert article.link
        assert article.published
        assert article.source
        assert article.region

        # Fields the LLM populates later — must still be at defaults
        assert article.relevance_score == 0
        assert article.category is None
        assert article.summary is None
```

### Test API failure

```python
def test_fetch_returns_empty_list_on_api_error(config):
    with patch(
        "dailyscout.sources.hackernews.requests.get",
        side_effect=ConnectionError("Network unreachable"),
    ):
        adapter = HackerNewsAdapter()
        articles = adapter.fetch(config)

    assert articles == []
```

!!! tip "Test LLM fields are untouched"
    Always assert that `relevance_score`, `category`, and `summary` are still at their default values after `fetch`. If a source accidentally populates them, the pipeline's LLM step will overwrite them anyway, but the test documents the contract clearly.

---

## Checklist

- [ ] All six required fields populated: `title`, `link`, `description`, `published`, `source`, `region`
- [ ] LLM fields (`relevance_score`, `category`, `reasoning`, `summary`) left at defaults
- [ ] `hours_back` config key respected to filter stale articles
- [ ] Articles deduplicated by URL (and optionally by normalized title)
- [ ] `fetch` returns `[]` on network/API failure (never `raise`)
- [ ] `pipeline.py` updated to instantiate your adapter
- [ ] Unit tests cover: successful fetch, field population, API failure fallback, LLM fields are defaults
- [ ] `uv run ruff check src/` passes

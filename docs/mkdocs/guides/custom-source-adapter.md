# Custom Source Adapter

This guide walks through building a source adapter that pulls articles into the Daily Scout pipeline from somewhere new: an API, a database, an internal feed. The adapter lives in **its own package** and is selected by name in `config.json`. You do not edit Daily Scout itself.

## Overview

<figure class="ds-figure" markdown="span">
  [![The pipeline names no adapter: it asks four registries, for sources, language models, delivery and stores, by the names in your configuration; your package adds a name through an entry point](../assets/diagrams/adapters.svg#only-light)](../assets/diagrams/adapters.svg)
  [![The pipeline names no adapter: it asks four registries, for sources, language models, delivery and stores, by the names in your configuration; your package adds a name through an entry point](../assets/diagrams/adapters-dark.svg#only-dark)](../assets/diagrams/adapters-dark.svg)
</figure>

The pipeline's first step is fetching raw articles. Two sources are built in:

| Name | Adapter | What it fetches |
|---|---|---|
| `rss` (default) | `RSSSource` | The RSS/Atom feeds in the bundled feed file, or the one `feed_path` names |
| `hackernews` | `HackerNewsSource` | Popular recent Hacker News stories (`hn_min_points`, `hn_max_stories`) |

A third source is a class implementing `SourceAdapter`, registered under a name through a Python entry point. `"source": "<name>"` then selects it, exactly as it selects a built-in, and it can be listed alongside the built-ins: `"source": ["rss", "<name>"]` scores its articles in the same pool as the feeds'.

!!! tip "Check the built-ins first"
    For Hacker News, set `"source": "hackernews"`; see the [configuration reference](../reference/configuration.md). For any site that publishes a feed, add the feed to a custom `feed_path` file instead of writing an adapter.

---

## The `SourceAdapter` Interface

```python title="src/dailyscout/sources/base.py"
class SourceAdapter(ABC):
    @classmethod
    def from_env(cls) -> "SourceAdapter":
        """Construct the adapter from the environment. The default takes no credentials."""
        return cls()

    @abstractmethod
    def fetch(self, config: dict[str, Any]) -> list[NewsArticle]:
        """Fetch articles from this source: de-duplicated, newer than ``hours_back``."""
```

`fetch` receives the full runtime `config`. At minimum, respect `config["hours_back"]` (default `24`) so "recent" means the same for every source.

Override `from_env()` if your source needs credentials: read them from the environment and raise `MissingCredentialError`, naming the variable, when one is missing. Credentials never go in `config.json`.

**Optional: say what answered.** A reader who relies on Daily Scout to tell them what matters also needs to know when a source went quiet because it broke. If yours reads several feeds or accounts, override `checks()` and return one `SourceCheck(name, answered, articles, problem)` for each, about the last `fetch`:

```python
def checks(self) -> list[SourceCheck]:
    return self._checks  # e.g. [SourceCheck("Lobsters", False, problem="HTTP 503")]
```

Something that failed did not answer; something with nothing new did. Keep addresses and credentials out of `problem`. Without `checks()`, your adapter counts as one source, which answered if `fetch` returned.

---

## The `NewsArticle` Dataclass

A source fills six fields; the LLM steps fill the rest later.

| Field | Notes |
|---|---|
| `title` | The headline, unmodified. |
| `link` | The canonical URL. **Never empty**: every delivered claim links its source. It is also the deduplication key, within a run and across runs. |
| `description` | What the model judges the article on. Strip HTML; keep it under ~500 characters. |
| `published` | A date string in any format; the pipeline does not parse it. |
| `source` | A human-readable site name, e.g. `"Lobsters"`. |
| `region` | A geographic tag such as `"EMEA"`, `"APAC"`, `"US/NORAM"`, or `"Global"` when the source is not regional. |

Leave `relevance_score`, `category`, `reasoning` and `summary` at their defaults.

---

## Step-by-step: a Lobsters adapter

[Lobsters](https://lobste.rs) publishes its front page as JSON at `https://lobste.rs/hottest.json`, with no authentication. That makes it a compact example.

### Step 1 — A package of its own

```
dailyscout-lobsters/
├── pyproject.toml
├── src/dailyscout_lobsters/__init__.py
└── tests/test_lobsters.py
```

### Step 2 — Implement the class

```python title="src/dailyscout_lobsters/__init__.py"
"""Lobsters source adapter for Daily Scout."""

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from dailyscout.helpers import strip_html
from dailyscout.models import NewsArticle
from dailyscout.sources.base import SourceAdapter

logger = logging.getLogger(__name__)

HOTTEST_URL = "https://lobste.rs/hottest.json"


class LobstersSource(SourceAdapter):
    """Stories on the Lobsters front page."""

    def fetch(self, config: dict[str, Any]) -> list[NewsArticle]:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=config.get("hours_back", 24))
        try:
            response = requests.get(HOTTEST_URL, timeout=10)
            response.raise_for_status()
            stories = response.json()
        except Exception as exc:
            logger.error("Could not fetch Lobsters: %s", exc)
            return []

        articles: list[NewsArticle] = []
        seen: set[str] = set()
        for story in stories:
            if datetime.fromisoformat(story["created_at"]) < cutoff:
                continue
            # A text post has no URL; link its discussion instead, never nothing.
            link = story.get("url") or story["comments_url"]
            if link in seen:
                continue
            seen.add(link)
            articles.append(
                NewsArticle(
                    title=story["title"],
                    link=link,
                    description=strip_html(story.get("description") or "")[:500]
                    or f"{story['score']} points on Lobsters, tagged {', '.join(story['tags'])}.",
                    published=story["created_at"],
                    source="Lobsters",
                    region="Global",
                )
            )
        return articles
```

Three rules this example follows, and yours should too:

- **Every network call has a timeout.** A run must never hang on one source.
- **Failure returns `[]` and logs at ERROR**, naming the source. The pipeline then ends as it does for an empty fetch; it does not crash.
- **No article is link-less.**

### Step 3 — Register it under a name

Declare an entry point in the `dailyscout.sources` group:

```toml title="pyproject.toml"
[project]
name = "dailyscout-lobsters"
version = "0.1.0"
dependencies = ["dailyscout", "requests"]

[project.entry-points."dailyscout.sources"]
lobsters = "dailyscout_lobsters:LobstersSource"
```

Install the package next to Daily Scout (`pip install -e ./dailyscout-lobsters`), then select it:

```json title="config.json"
{
  "source": ["rss", "lobsters"],
  "hours_back": 24
}
```

Here Lobsters is combined with the RSS feeds. `"source": "lobsters"` alone would make it the only source.

`dailyscout check` confirms the name resolves. An unknown name fails with the list of registered sources, and a name that collides with a built-in (`rss`, `hackernews`) is refused rather than silently replacing it.

---

## Configuration

Read your own settings from `config` inside `fetch`, with defaults, as the built-ins do with `feed_path` or `hn_min_points`. Daily Scout's schema does not know your keys: `check` warns that they are unknown but does not fail. Validate them yourself if a wrong value would silently change what is fetched.

---

## Testing

Mock the HTTP call. Daily Scout's own test suite refuses real network access, and yours should too.

```python title="tests/test_lobsters.py"
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from dailyscout_lobsters import LobstersSource

NOW = datetime.now(timezone.utc).isoformat()


def _response(stories):
    response = MagicMock()
    response.json.return_value = stories
    return response


def _story(**overrides):
    story = {
        "title": "A story",
        "url": "https://example.com/a",
        "comments_url": "https://lobste.rs/s/abc/a_story",
        "created_at": NOW,
        "score": 20,
        "tags": ["programming"],
        "description": "",
    }
    return {**story, **overrides}


def test_a_story_becomes_an_article():
    with patch("dailyscout_lobsters.requests.get", return_value=_response([_story()])):
        (article,) = LobstersSource().fetch({"hours_back": 24})
    assert article.link == "https://example.com/a"
    assert article.source == "Lobsters"
    assert article.relevance_score == 0  # left for the LLM step


def test_a_text_post_links_its_discussion():
    with patch("dailyscout_lobsters.requests.get", return_value=_response([_story(url="")])):
        (article,) = LobstersSource().fetch({"hours_back": 24})
    assert article.link == "https://lobste.rs/s/abc/a_story"


def test_a_failure_yields_nothing():
    with patch("dailyscout_lobsters.requests.get", side_effect=ConnectionError("down")):
        assert LobstersSource().fetch({"hours_back": 24}) == []
```

---

## Checklist

- [ ] All six source fields populated; `link` never empty
- [ ] LLM fields left at their defaults
- [ ] `hours_back` respected
- [ ] Articles deduplicated by link
- [ ] Every network call has a timeout
- [ ] `fetch` returns `[]` and logs at ERROR on failure; it never raises
- [ ] `checks()` reports a failure, so that an empty list is not taken for a quiet day
- [ ] Credentials, if any, read in `from_env()` from the environment
- [ ] Registered in the `dailyscout.sources` entry-point group under a name that is not a built-in
- [ ] Tests mock the network: a successful fetch, a link-less item, a failure

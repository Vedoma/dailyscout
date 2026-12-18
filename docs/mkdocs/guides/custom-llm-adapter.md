# Custom LLM Adapter

This guide walks through building a custom LLM adapter so you can plug any language model into the Daily Scout pipeline. The adapter lives in **its own package** and is selected by name in `config.json`; you do not edit Daily Scout itself.

## Overview

<figure class="ds-figure" markdown="span">
  [![The pipeline names no adapter: it asks four registries, for sources, language models, delivery and stores, by the names in your configuration; your package adds a name through an entry point](../assets/diagrams/adapters.svg#only-light)](../assets/diagrams/adapters.svg)
  [![The pipeline names no adapter: it asks four registries, for sources, language models, delivery and stores, by the names in your configuration; your package adds a name through an entry point](../assets/diagrams/adapters-dark.svg#only-dark)](../assets/diagrams/adapters-dark.svg)
</figure>

Daily Scout uses a two-step LLM pipeline: **filter & categorize** (score articles for relevance) followed by **generate summaries** (write concise summaries for each article that passed). Both steps are delegated to an `LLMAdapter` instance constructed by the pipeline.

The built-in adapters (`claude`, `openai`, `gemini`, `litellm`) all follow the same pattern. Adding a provider means:

1. Implementing the `LLMAdapter` ABC, including `from_env()` if the provider needs a credential.
2. Registering it under a name through the `dailyscout.llm` entry point, in your package's `pyproject.toml`.
3. Setting `"llm_provider": "<name>"` in `config.json`.

!!! tip "Check LiteLLM first"
    The built-in `litellm` provider already reaches 100+ models — Mistral, Groq, Ollama and more — with no adapter to write. Build your own when you need something LiteLLM does not do.

---

## The `LLMAdapter` Interface

```python title="src/dailyscout/llm/base.py"
from abc import ABC, abstractmethod
from typing import Any

from ..models import NewsArticle


class LLMAdapter(ABC):
    """Interface that all LLM adapters must implement."""

    @classmethod
    def from_env(cls) -> "LLMAdapter":
        """Construct the adapter from the environment.

        The default takes no credentials. Override it to read yours and raise
        MissingCredentialError, naming the variable, when it is absent.
        """
        return cls()

    @abstractmethod
    def filter_and_categorize(
        self,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> list[NewsArticle]:
        """Score and categorize articles for relevance.

        Returns the top-N relevant articles sorted by descending score.
        Articles that don't meet the minimum score threshold are excluded.
        """
        ...

    @abstractmethod
    def generate_summaries(
        self,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> list[NewsArticle]:
        """Generate concise summaries for each article in-place.

        Every article in the returned list is guaranteed to have a non-empty
        ``summary`` attribute (falling back to a truncated description).
        """
        ...
```

Both methods receive the full runtime `config` dict so adapters can read user-defined settings (batch size, model name, score thresholds, etc.) without constructor injection. The pipeline constructs the adapter with `from_env()`, before any article is fetched, so a missing credential stops the run before anything is spent.

**Reporting usage.** `LLMAdapter` also has a non-abstract `usage()`, which the run logs once the model work is over, one line per model (ADR-0020). Call `self._record_usage(model, input_tokens, output_tokens)` once per successful response, with the counts your provider returned; pass `None` for a count it did not return, and it is recorded as missing rather than as zero. An adapter that never calls it still works: the log says its usage was not reported.

**The knowledge base.** `LLMAdapter` also has a non-abstract `extract_mentions(articles, config)`, which only `dailyscout kb build` calls (ADR-0023). Without it, your adapter works for digests and `kb build` reports that the provider does not support the knowledge base. To support it, return one `ArticleMentions(article, organisations, themes)` per article you processed, where `organisations` is a list of `OrganisationMention(name, statement)` and `themes` the profile interests the article matches; leave out any article whose call failed, so a later build sends it again. The built-in adapters share their prompt and answer validation in `dailyscout.llm._extract`.

---

## Shared Helpers (`llm/_shared.py`)

The module `src/dailyscout/llm/_shared.py` contains prompt-building and post-processing utilities that all adapters should reuse. You are not required to use them, but they give you consistency with the built-in adapters for free.

| Function | Purpose |
|---|---|
| `build_filter_system(config)` | Returns the system prompt for the scoring step, judged against the reader's `profile` when one is configured, and neutral otherwise |
| `build_summarize_system(config)` | Returns the system prompt for the summarization step, framing "why it matters" for the profile's `role` |
| `format_articles_for_filtering(batch)` | Formats a batch of `NewsArticle` objects into a numbered text block ready to paste into a filter prompt |
| `format_articles_for_summarizing(articles)` | Same idea for summarization prompts. Includes each article's own text when `fetch_article_text` supplied it |
| `apply_scores_to_batch(batch, results, min_score)` | Writes `relevance_score`, `category`, and `reasoning` back onto articles; returns only the articles that pass `min_score` and are not categorized as `"Skip"` |
| `apply_summaries(articles, summaries)` | Writes `summary` fields back onto articles from a list of `{"article_number": int, "summary": str}` dicts |
| `ensure_fallback_summaries(articles)` | Sets a truncated description as the summary for any article still missing one — call this at the end of `generate_summaries` |

!!! tip "Always call `ensure_fallback_summaries`"
    Even if your model call succeeds, partial responses can leave some articles without summaries. Always call `ensure_fallback_summaries(articles)` before returning from `generate_summaries`.

---

## Step-by-step: Building a `MistralAdapter`

### Step 1 — A package of its own

```
dailyscout-mistral/
├── pyproject.toml
├── src/dailyscout_mistral/__init__.py
└── tests/test_mistral.py
```

### Step 2 — Implement the class

```python title="src/dailyscout_mistral/__init__.py"
"""Mistral AI LLM adapter for Daily Scout."""

import json
import logging
import time
from typing import Any

from mistralai import Mistral  # pip install mistralai

from dailyscout.helpers import _call_with_retry
from dailyscout.llm._shared import (
    apply_scores_to_batch,
    apply_summaries,
    build_filter_system,
    build_summarize_system,
    ensure_fallback_summaries,
    format_articles_for_filtering,
    format_articles_for_summarizing,
)
from dailyscout.llm.base import LLMAdapter
from dailyscout.models import NewsArticle
from dailyscout.plugins import require_env

logger = logging.getLogger(__name__)


class MistralAdapter(LLMAdapter):
    """LLM adapter backed by Mistral AI."""

    @classmethod
    def from_env(cls) -> "MistralAdapter":
        # Raises MissingCredentialError naming the variable when it is unset.
        return cls(api_key=require_env("MISTRAL_API_KEY", "Mistral"))

    def __init__(self, api_key: str) -> None:
        self._client = Mistral(api_key=api_key)

    # ------------------------------------------------------------------
    # filter_and_categorize
    # ------------------------------------------------------------------

    def filter_and_categorize(
        self,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> list[NewsArticle]:
        batch_size: int = config.get("batch_size", 5)
        model: str = config.get("model_filter", config.get("model", "mistral-small-latest"))
        min_score: int = config.get("min_relevance_score", 5)
        top_n: int = config.get("top_n_stories", 10)
        sleep_s: float = config.get("batch_sleep_seconds", 1.0)
        max_attempts: int = config.get("retry_max_attempts", 3)

        filtered: list[NewsArticle] = []

        for i in range(0, len(articles), batch_size):
            batch = articles[i : i + batch_size]
            prompt = (
                "Analyze these articles and return a JSON object with key 'results', "
                "where each element has: article_number (int), score (0-10), "
                "category ('Tech'|'Business'|'Skip'), reasoning (str).\n\n"
                f"{format_articles_for_filtering(batch)}"
            )

            system = build_filter_system(config)

            try:
                def _make_call(p=prompt, m=model, s=system):
                    response = self._client.chat.complete(
                        model=m,
                        messages=[
                            {"role": "system", "content": s},
                            {"role": "user", "content": p},
                        ],
                        response_format={"type": "json_object"},
                    )
                    return response

                response = _call_with_retry(_make_call, max_attempts=max_attempts)
                self._record_usage(
                    model, response.usage.prompt_tokens, response.usage.completion_tokens
                )
                raw = json.loads(response.choices[0].message.content)
                results = raw.get("results", [])
                filtered.extend(apply_scores_to_batch(batch, results, min_score))
                time.sleep(sleep_s)

            except Exception as e:
                logger.error("Filtering failed for batch at index %d: %s — skipping", i, e)

        filtered.sort(key=lambda x: x.relevance_score, reverse=True)
        logger.info("Filtered to %d relevant articles", len(filtered))
        return filtered[:top_n]

    # ------------------------------------------------------------------
    # generate_summaries
    # ------------------------------------------------------------------

    def generate_summaries(
        self,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> list[NewsArticle]:
        model: str = config.get("model_summarize", config.get("model", "mistral-medium-latest"))
        max_attempts: int = config.get("retry_max_attempts", 3)

        prompt = (
            "Summarize each article in 2-3 sentences. Return a JSON object with key "
            "'summaries', where each element has: article_number (int), summary (str).\n\n"
            f"{format_articles_for_summarizing(articles)}"
        )

        system = build_summarize_system(config)

        try:
            def _make_call(p=prompt, m=model, s=system):
                return self._client.chat.complete(
                    model=m,
                    messages=[
                        {"role": "system", "content": s},
                        {"role": "user", "content": p},
                    ],
                    response_format={"type": "json_object"},
                )

            response = _call_with_retry(_make_call, max_attempts=max_attempts)
            self._record_usage(
                model, response.usage.prompt_tokens, response.usage.completion_tokens
            )
            raw = json.loads(response.choices[0].message.content)
            apply_summaries(articles, raw.get("summaries", []))

        except Exception as e:
            logger.error("Batch summarization failed: %s — falling back to descriptions", e)

        ensure_fallback_summaries(articles)
        logger.info("Summaries generated")
        return articles
```

!!! note "JSON mode vs tool-calling"
    This example uses Mistral's JSON mode for simplicity. If your model supports structured tool-calling (like Claude or OpenAI), using that approach produces more reliable outputs because the schema is enforced by the API rather than by prompt alone.

### Step 3 — Handle batching carefully

The filter step processes articles in batches because prompts have token limits. The `format_articles_for_filtering` helper starts numbering at 1 within each batch, which is why `apply_scores_to_batch` uses `article_number - 1` as an index into the batch slice, not the full article list.

!!! warning "Keep batch indices consistent"
    If you write a custom formatter, make sure your article numbers start at 1 and correspond to positions within the **current batch**, not the overall list.

---

## Registration

### Step 4 — Register it under a name

Declare an entry point in the `dailyscout.llm` group:

```toml title="pyproject.toml"
[project]
name = "dailyscout-mistral"
version = "0.1.0"
dependencies = ["dailyscout", "mistralai"]

[project.entry-points."dailyscout.llm"]
mistral = "dailyscout_mistral:MistralAdapter"
```

Install it next to Daily Scout (`pip install -e ./dailyscout-mistral`). The registry discovers it on first lookup, so `"llm_provider": "mistral"` now selects it; `pipeline.py` never names an adapter. A name that collides with a built-in is refused rather than silently replacing it, and an unknown name fails with the list of registered providers.

---

## Configuration

Set `llm_provider` in your `config.json`:

```json title="config.json"
{
  "llm_provider": "mistral",
  "model": "mistral-small-latest",
  "model_filter": "mistral-small-latest",
  "model_summarize": "mistral-medium-latest",
  "batch_size": 5,
  "min_relevance_score": 5,
  "top_n_stories": 10,
  "batch_sleep_seconds": 1.0,
  "retry_max_attempts": 3
}
```

Set the API key as an environment variable (never commit secrets):

```bash
export MISTRAL_API_KEY="your-key-here"
```

`dailyscout check` confirms that `mistral` resolves. Its list of required environment variables covers the built-in providers only; your adapter's `from_env()` is what reports a missing key, by name, when a run starts.

!!! tip "Model-specific keys"
    Use `model_filter` and `model_summarize` when you want different models for the two stages — a smaller, cheaper model for scoring and a larger model for writing summaries. Both fall back to `model` if not set.

---

## Testing

### Fixtures

```python title="tests/test_mistral.py"
import pytest
from unittest.mock import MagicMock, patch

from dailyscout_mistral import MistralAdapter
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
        ),
        NewsArticle(
            title="Celebrity spotted at music festival",
            link="https://example.com/gossip",
            description="Pop star attends major summer festival.",
            published="2025-01-01",
            source="TMZ",
            region="US/NORAM",
        ),
    ]


@pytest.fixture
def config():
    return {
        "model": "mistral-small-latest",
        "min_relevance_score": 5,
        "batch_size": 5,
        "top_n_stories": 10,
        "batch_sleep_seconds": 0,
        "retry_max_attempts": 1,
    }
```

### Test `filter_and_categorize`

```python
def test_filter_and_categorize_scores_articles(articles, config):
    mock_response = MagicMock()
    mock_response.choices[0].message.content = '''{
        "results": [
            {"article_number": 1, "score": 8, "category": "Tech", "reasoning": "Relevant EU tech policy"},
            {"article_number": 2, "score": 2, "category": "Skip", "reasoning": "Not tech-related"}
        ]
    }'''

    with patch("dailyscout_mistral.Mistral") as MockClient:
        MockClient.return_value.chat.complete.return_value = mock_response
        adapter = MistralAdapter(api_key="test-key")
        result = adapter.filter_and_categorize(articles, config)

    assert len(result) == 1
    assert result[0].title == "EU AI Act enters into force"
    assert result[0].relevance_score == 8
    assert result[0].category == "Tech"
```

### Test `generate_summaries`

```python
def test_generate_summaries_populates_summary(articles, config):
    # Pre-populate scores so articles look like they passed filtering
    articles[0].relevance_score = 8
    articles[0].category = "Tech"

    mock_response = MagicMock()
    mock_response.choices[0].message.content = '''{
        "summaries": [
            {"article_number": 1, "summary": "The EU AI Act is now law."},
            {"article_number": 2, "summary": "A celebrity attended a festival."}
        ]
    }'''

    with patch("dailyscout_mistral.Mistral") as MockClient:
        MockClient.return_value.chat.complete.return_value = mock_response
        adapter = MistralAdapter(api_key="test-key")
        result = adapter.generate_summaries(articles, config)

    assert result[0].summary == "The EU AI Act is now law."


def test_generate_summaries_falls_back_on_api_error(articles, config):
    with patch("dailyscout_mistral.Mistral") as MockClient:
        MockClient.return_value.chat.complete.side_effect = RuntimeError("API down")
        adapter = MistralAdapter(api_key="test-key")
        result = adapter.generate_summaries(articles, config)

    # Fallback: description truncated to 200 chars + "…"
    for article in result:
        assert article.summary is not None
        assert len(article.summary) > 0
```

!!! tip "Test the fallback path"
    Always add a test that forces an exception from the API call and asserts that every article still has a non-empty `summary`. The `ensure_fallback_summaries` helper makes this easy to guarantee.

---

## Checklist

- [ ] `filter_and_categorize` returns articles sorted by `relevance_score` descending, capped at `top_n_stories`
- [ ] `generate_summaries` calls `ensure_fallback_summaries` before returning
- [ ] Each successful response's token counts are passed to `self._record_usage` (optional, but without it the run cannot report your adapter's usage)
- [ ] Registered in the `dailyscout.llm` entry-point group under a name that is not a built-in
- [ ] Credentials read in `from_env()`, from the environment, raising `MissingCredentialError` (via `require_env`) when absent — never from the config file
- [ ] Unit tests cover: successful scoring, score below threshold (article excluded), API failure fallback
- [ ] A test that `from_env()` raises `MissingCredentialError` without the key
- [ ] `uv run ruff check src/` passes

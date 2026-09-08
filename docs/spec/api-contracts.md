# API Contracts: Daily Scout

**Version:** 1.0 | **Status:** Draft | **Last Updated:** 2026-09-07
**Tech Spec Reference:** [docs/spec/technical-spec.md §3](./technical-spec.md)

> **Brownfield baseline.** Daily Scout exposes **no HTTP API**. Its public contract — the
> surface a consumer can depend on and that a change can break — is threefold:
>
> 1. the **CLI** (§1),
> 2. the **JSON configuration schema** (§2),
> 3. the three **adapter base classes** third-party code subclasses (§3).
>
> This document specifies those. Anything not listed here is an implementation detail with
> no compatibility guarantee.

## 1. CLI Contract

Console script: `dailyscout = "dailyscout.cli:cli"`.

### `dailyscout run`

| Option | Type | Default | Behaviour |
|---|---|---|---|
| `--config` | path string | `None` | Config file to load |
| `--dry-run` | flag | `false` | Fetch + filter only; print to stdout; skip summarise and deliver |
| `--verbose` | flag | `false` | Root log level `DEBUG` |

Config resolution: `--config` → `$DAILYSCOUT_CONFIG` → `None` (defaults only).

**Exit codes — the whole set:**

| Code | Meaning |
|---|---|
| `0` | Digest delivered, or `--dry-run` completed |
| `1` | Adapter could not be built (missing credential), no articles fetched, nothing survived filtering, or `deliver()` returned `False` |

An uncaught exception is **not** exit 1 — it is an unhandled traceback (§9 of the tech
spec). Notably `EmailAdapter.from_env()` raises `KeyError` on a missing SMTP variable rather
than returning `None`, so the email path exits differently from every other adapter.

**Stdout contract (dry-run only):** a header line
`[dry-run] {n} articles passed filtering:` followed by one `  [{category}] {title}` line per
article. Everything else goes to the logger on stderr.

### `dailyscout init`

No options. Writes `config.json` into the **current working directory** from the 8 default
keys. Prints a skip message and exits `0` if the file already exists. Never overwrites.

There is no `--version` option.

## 2. Configuration Schema

JSON object, **shallow-merged** over the defaults. No validation, no schema file, no
rejection of unknown keys.

| Key | Type | Default | Consumed by |
|---|---|---|---|
| `top_n_stories` | int | `10` | LLM filter — truncation |
| `hours_back` | int | `24` | RSS — recency window |
| `min_relevance_score` | int | `5` | LLM filter — survival threshold |
| `batch_size` | int | `5` | LLM filter — articles per call |
| `entries_per_feed` | int | `20` | RSS — per-feed cap |
| `llm_provider` | string | `"claude"` | `claude` \| `openai` \| `gemini` \| `litellm` |
| `model` | string | `"claude-sonnet-4-20250514"` | Both LLM tasks unless overridden |
| `retry_max_attempts` | int | `3` | LLM calls **only** |
| `delivery_platform` | string | *(absent; falls back to `"slack"`)* | `slack` \| `teams` \| `googlechat` \| `email` |
| `batch_sleep_seconds` | float | *(absent; falls back to `1.0`)* | Pause between successful batches |
| `model_filter` | string | *(absent; falls back to `model`)* | Filter task |
| `model_summarize` | string | *(absent; falls back to `model`)* | Summarise task |
| `user_context` | object | *(absent; falls back to `{}`)* | Prompt personalisation |

`user_context` accepts `industry`, `region` and `focus`; when any is present the default
prompt persona is replaced. Because the merge is shallow, **supplying `user_context` replaces
the whole object** — partial override is not possible.

**Unrecognised values do not error.** An unknown `llm_provider` silently selects Claude; an
unknown `delivery_platform` silently selects Slack. There is no feed-path key.

## 3. Adapter Interfaces

The extension contract. All three are `abc.ABC` subclasses in `src/dailyscout/{sources,llm,delivery}/base.py`.

### 3.1 `SourceAdapter`

```python
@abstractmethod
def fetch(self, config: dict[str, Any]) -> list[NewsArticle]: ...
```

Returns articles with source fields populated and LLM fields at their defaults. Implementors
own their own recency filtering and deduplication. Sole implementation: `RSSSource`.

### 3.2 `LLMAdapter`

```python
@abstractmethod
def filter_and_categorize(self, articles: list[NewsArticle],
                          config: dict[str, Any]) -> list[NewsArticle]: ...

@abstractmethod
def generate_summaries(self, articles: list[NewsArticle],
                       config: dict[str, Any]) -> list[NewsArticle]: ...
```

`filter_and_categorize` must return at most `top_n_stories` articles, each scoring at least
`min_relevance_score` and not categorised `Skip`, sorted by descending score.
`generate_summaries` must guarantee a non-`None` `summary` on every returned article,
falling back to a truncated description. Implementations: `ClaudeAdapter`, `OpenAIAdapter`,
`GeminiAdapter`, `LiteLLMAdapter`.

### 3.3 `DeliveryAdapter`

```python
@abstractmethod
def format_message(self, articles: list[NewsArticle]) -> Any: ...

@abstractmethod
def deliver(self, message: Any) -> bool: ...
```

`format_message` returns a platform-specific payload — the base type is `Any`; the webhook
adapters narrow it to `dict[str, Any]` and `EmailAdapter` to `MIMEMultipart`. `deliver`
returns success as a bare `bool`; **no error detail reaches the caller**. Implementations:
`SlackAdapter`, `TeamsAdapter`, `GoogleChatAdapter`, `EmailAdapter`.

### 3.4 Registration — what does *not* exist

There is **no plugin registry, no `register()` decorator, no `create_*()` factory and no
entry-point group**. `pyproject.toml` declares no plugin entry points. Adapter selection is a
hard-coded `if/elif` chain in `pipeline.py`, so **a third party cannot add an adapter without
editing core** — subclassing the ABC is necessary but not sufficient.

ADR-0002 specifies this registry, along with method names (`score_articles`,
`summarize_articles`, `format`, `send`, `fetch(hours_back, max_entries)`) that do not match
the real signatures above. The ADR is `accepted` and therefore immutable (C4): reconciling it
requires a **superseding ADR**, not an edit. Tracked as issues #62–#65.

[ADR CANDIDATE: supersede ADR-0002 with the registry design that is actually built.]

## 4. Delivery Payload Contracts

Rendered output is part of the observable contract; Slack and Teams are pinned by syrupy
snapshots (`tests/__snapshots__/*.ambr`, five scenarios each, frozen clock
`2026-01-01 12:00:00`). Google Chat and Email have **no snapshot coverage**.

Every adapter emits each article's source URL — Slack `<link|Read more →>`, Teams
`[title](link)`, Google Chat `<link|title>`, Email a bare URL plus `<a href>`. This is what
makes constitution **C12** hold today, and a change that dropped links would breach it.

Articles are partitioned into `Tech` and `Business`; **any other category is dropped from the
body** while still counting toward the Slack footer total.

## 5. Compatibility Notes

No interface here is versioned, deprecated or guaranteed. The package declares `0.1.0` while
the project is tagged `v0.4.0` (tech spec §9.2), so consumers have no reliable version signal.

[OPEN - REQUIRES INPUT] Whether these three surfaces become semver-guaranteed, and from
which release.

## 6. Revision History

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-09-07 | Initial brownfield baseline for v0.4.0. |

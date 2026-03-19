# Daily Scout

**AI-powered news curation platform** — fetch, filter, score, summarise, deliver.

Daily Scout pulls articles from RSS feeds, uses LLMs to score relevance and generate
summaries, then delivers a curated digest to your team's preferred platform.

## Features

- **Multiple LLM providers** — Claude, OpenAI, Gemini, or 100+ via LiteLLM
- **Multiple delivery platforms** — Slack, Microsoft Teams, Google Chat, Email
- **Per-task model routing** — use a cheap model for filtering, a strong model for summaries
- **Customisable context** — tailor scoring to your industry, region, and focus areas
- **Extensible** — add custom adapters for new LLMs, delivery platforms, or data sources

## Quick start

```bash
# Install
uv sync

# Scaffold config
dailyscout init

# Edit config.json with your LLM provider and delivery platform

# Run a dry run (no delivery)
dailyscout run --dry-run --verbose

# Run for real
dailyscout run
```

See the [Quickstart guide](getting-started/quickstart.md) for a detailed walkthrough.

## Architecture

```
RSS feeds → Fetch → Filter & Score (LLM) → Summarise (LLM) → Deliver
```

The pipeline is built on an adapter pattern:

- **Source adapters** fetch articles (currently RSS; extensible to HackerNews, Reddit, etc.)
- **LLM adapters** score and summarise articles (Claude, OpenAI, Gemini, LiteLLM)
- **Delivery adapters** format and send the digest (Slack, Teams, Google Chat, Email)

## License

Apache 2.0 — see [LICENSE](https://github.com/Vedoma/dailyscout/blob/main/LICENSE).

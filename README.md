<img width="1928" height="542" alt="daily_scout_primary_logo_readme" src="https://github.com/user-attachments/assets/6262a4fd-9a98-4f1d-be22-3da76b12b561" />

<br>

<p align="center">
  <img src="https://github.com/Vedoma/dailyscout/actions/workflows/ci.yml/badge.svg?branch=develop" alt="CI">
  <img src="https://img.shields.io/github/license/Vedoma/dailyscout" alt="License">
  <img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="Python">
  <img src="https://img.shields.io/pypi/v/dailyscout" alt="PyPI">
</p>

# Daily Scout

AI-powered news curation platform — fetch articles from global RSS feeds, filter and score them with an LLM, generate concise summaries, and deliver a curated digest to your team.

## Features

- **Multi-region sources** — APAC, EMEA, US/NORAM feeds out of the box
- **LLM filtering** — scores and categorises articles for relevance (Tech / Business / Skip)
- **Concise summaries** — 2-3 sentence digests written for busy professionals
- **Pluggable adapters** — swap LLM providers, delivery targets, or feed sources without touching the core pipeline
- **Multi-platform delivery** — Block Kit formatted Slack digest, Microsoft Teams Adaptive Cards, Google Chat messages, or plain-text/HTML Email via SMTP

## Architecture

```
dailyscout run  →  pipeline.main()
                ├── SourceAdapter   (RSSSource | HackerNewsSource)
                ├── LLMAdapter      (ClaudeAdapter | OpenAIAdapter | GeminiAdapter | LiteLLMAdapter)
                └── DeliveryAdapter (SlackAdapter | TeamsAdapter | GoogleChatAdapter | EmailAdapter)
```

Each layer is an abstract base class resolved by name through a registry — add a provider by implementing the interface and registering it, from your own package via the `dailyscout.llm`, `dailyscout.delivery` or `dailyscout.sources` entry-point groups. No change to `pipeline.py` is needed (ADR-0010).

## Quick Start

### 1. Install

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) if you haven't already:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then sync the project (creates a virtualenv and installs all dependencies):

```bash
uv sync
```

### 2. Configure

```bash
cp config.example.json config.json
# edit config.json — set model, top_n_stories, hours_back, etc.
```

### 3. Set environment variables

**LLM provider** (pick one):

```bash
export ANTHROPIC_API_KEY=sk-ant-...      # Claude (default)
export OPENAI_API_KEY=sk-...             # OpenAI
export GOOGLE_API_KEY=...                # Gemini
# LiteLLM reads whichever key its model string requires
```

**Delivery platform** (pick one):

```bash
export SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...   # Slack (default)
export TEAMS_WEBHOOK_URL=https://...                             # Microsoft Teams
export GOOGLE_CHAT_WEBHOOK_URL=https://chat.googleapis.com/...  # Google Chat
export EMAIL_SMTP_HOST=smtp.example.com                          # Email (SMTP)
export EMAIL_SMTP_PORT=587
export EMAIL_FROM=digest@example.com
export EMAIL_TO=team@example.com
export EMAIL_USERNAME=digest@example.com
export EMAIL_PASSWORD=secret
```

### 4. Run

```bash
uv run dailyscout check      # validate config.json, list the variables it needs
uv run dailyscout run        # fetch, filter, summarise, deliver
uv run dailyscout report     # what was delivered over the last 30 days
```

## Configuration

`config.json` overrides any key in the built-in defaults:

| Key | Default | Description |
|-----|---------|-------------|
| `llm_provider` | `claude` | LLM backend: `claude` / `openai` / `gemini` / `litellm` |
| `model` | `claude-sonnet-4-20250514` | Model ID (provider-specific) |
| `delivery_platform` | `slack` | Delivery target: `slack` / `teams` / `googlechat` / `email` |
| `top_n_stories` | `10` | Max articles in digest |
| `hours_back` | `24` | Fetch window in hours |
| `min_relevance_score` | `5` | Minimum score (0–10) to include |
| `batch_size` | `5` | Articles per LLM filtering call |
| `entries_per_feed` | `20` | Max entries fetched per RSS feed |
| `retry_max_attempts` | `3` | Retries on a failed LLM call (delivery is not retried) |

A default set of feeds ships with the package; point `feed_path` at your own JSON file to replace it. Every key is listed in the [configuration reference](https://vedoma.github.io/dailyscout/reference/configuration/), and `dailyscout check` validates a config without running anything.

## Development

```bash
# Run tests
uv run pytest tests/ -v

# Lint
uv run ruff check src/

# Format
uv run ruff format src/
```

## License

Apache 2.0 — see [LICENSE](./LICENSE).

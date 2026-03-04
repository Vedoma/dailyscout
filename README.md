<img width="2400" height="901" alt="daily_scout_primary_logo_readme" src="https://github.com/user-attachments/assets/985373c9-99e4-4957-950b-13c7f02e6d9e" />

# Daily Scout

AI-powered news curation platform — fetch articles from global RSS feeds, filter and score them with an LLM, generate concise summaries, and deliver a curated digest to your team.

## Features

- **Multi-region sources** — APAC, EMEA, US/NORAM feeds out of the box
- **LLM filtering** — scores and categorises articles for relevance (Tech / Business / Skip)
- **Concise summaries** — 2-3 sentence digests written for busy professionals
- **Pluggable adapters** — swap LLM providers, delivery targets, or feed sources without touching the core pipeline
- **Slack delivery** — Block Kit formatted digest posted via Incoming Webhook

## Architecture

```
runner.py  →  pipeline.main()
                ├── SourceAdapter  (RSSSource)
                ├── LLMAdapter     (ClaudeAdapter)
                └── DeliveryAdapter (SlackAdapter)
```

Each layer is an abstract base class — add new providers by implementing the interface and wiring them into `pipeline.py`.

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

```bash
export ANTHROPIC_API_KEY=sk-ant-...
export SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
```

### 4. Run

```bash
uv run python runner.py
```

## Configuration

`config.json` overrides any key in the built-in defaults:

| Key | Default | Description |
|-----|---------|-------------|
| `model` | `claude-sonnet-4-20250514` | Anthropic model ID |
| `top_n_stories` | `10` | Max articles in digest |
| `hours_back` | `24` | Fetch window in hours |
| `min_relevance_score` | `5` | Minimum score (0–10) to include |
| `batch_size` | `5` | Articles per LLM filtering call |
| `entries_per_feed` | `20` | Max entries fetched per RSS feed |
| `retry_max_attempts` | `3` | Retries on API failure |

Feed sources are configured in `feeds/default.json`.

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

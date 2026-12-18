<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/mkdocs/assets/images/banner-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/mkdocs/assets/images/banner.svg">
    <img src="https://raw.githubusercontent.com/Vedoma/dailyscout/main/docs/mkdocs/assets/images/banner.png" alt="DailyScout — Reads ahead. Reports back." width="600">
  </picture>
</p>

<br>

<p align="center">
  <img src="https://github.com/Vedoma/dailyscout/actions/workflows/ci.yml/badge.svg?branch=develop" alt="CI">
  <img src="https://img.shields.io/github/license/Vedoma/dailyscout" alt="License">
  <img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="Python">
  <a href="https://pypi.org/project/dailyscout/"><img src="https://img.shields.io/pypi/v/dailyscout" alt="PyPI"></a>
  <a href="https://scorecard.dev/viewer/?uri=github.com/Vedoma/dailyscout"><img src="https://api.scorecard.dev/projects/github.com/Vedoma/dailyscout/badge" alt="OpenSSF Scorecard"></a>
</p>

# Daily Scout

Daily Scout is a self-hosted scout for the field you follow. Every day it reads the sources you choose (RSS feeds, newsletters, YouTube channels, blogs, Hacker News, X and research papers), judges each item against the reader you describe, using the language model of your choice, and remembers what it has read. It reports back daily, weekly or monthly in Slack, Teams, Google Chat or email, and builds a knowledge base you can question, with every claim linked to its source.

## Features

- **Sources** — 24 bundled RSS feeds across APAC, EMEA and US/NORAM, checked collections for health AI, health regulation and veterinary medicine (`feed_collections`), your own feed file, and Hacker News; list several and they are combined, with duplicates removed. Substack newsletters, YouTube channels and blogs go in your feed file — `dailyscout discover <address>` finds their feeds — with paid Substack posts read in full with your own login, and relevant videos optionally watched by a Gemini model. X accounts are read through X's official API with your own token, bounded per run and by a monthly budget. Research papers are read by discipline from arXiv, HAL and preprint servers such as bioRxiv, medRxiv and ChemRxiv, with no key, each summarised from its abstract
- **Scoring for your reader** — describe who is reading in a `profile` (role, sector, region, interests, topics to ignore, organisations to watch) and articles are judged against that situation; with no profile they are scored for general interest
- **Concise summaries** — 2–3 sentences written for busy professionals, from the full post when the feed carries it, and optionally from the article's own page rather than the feed's teaser (`fetch_article_text`, with the `fulltext` extra)
- **Daily, weekly or monthly** — with `delivery_schedule` set to `weekly` or `monthly`, daily runs collect relevant articles and the first run on or after the delivery day sends the period's best; a missed run delays the digest instead of losing it
- **No repeats** — delivered articles are remembered in a local SQLite file, so a later run never sends the same story twice; history is pruned after `retention_days` (default 365)
- **Period reports** — `dailyscout report --since 2w` prints, as Markdown, what was delivered over a past window and why each article was selected
- **A knowledge base you own** — `dailyscout kb build` turns what was read into linked Markdown pages: one per recurring or watched organisation, per profile interest, per topic, per world area and per month, every statement citing its article. With `kb_scope: "kept"` it learns from every relevant article a run scored, not only the digest. Each article goes to the model once; rebuilding is free, and your own `notes/` are never touched
- **A research assistant** — `dailyscout kb ask "…"` understands the question first (synonyms, regions, how recent), picks recent articles with a share for each region you compare, and answers in sections, every sentence citing its sources, with figures it counted itself; asked what to do, it adds suggestions, each labelled as an inference and citing what it rests on. `dailyscout kb trends` shows what is rising, counted, with no model. `dailyscout kb serve` offers all of it to other agents and editors over MCP, read-only
- **Multi-platform delivery** — Slack (Block Kit), Microsoft Teams (Adaptive Cards), Google Chat, or plain-text/HTML email over SMTP
- **Safe with untrusted feeds** — article text reaches the model marked as data, the model's answers are validated, and every output escapes titles and summaries, so a hostile feed item cannot ping your channel or plant a link
- **Full text kept** — every delivered or collected item keeps its text for a year, and `dailyscout report --with-text` shows it, so you can read a post without opening the platform
- **Visible cost** — each run logs its model calls and tokens per model, and, with your own `prices`, what it cost; `dailyscout cost --since 30d` shows a past period's total per model, per command and per paid source, and what a month costs at that rate
- **Pluggable adapters** — add an LLM provider, delivery target or source from your own package, through entry points, without touching the core pipeline

## Architecture

```
dailyscout run  →  pipeline.main()
                ├── SourceAdapter   (RSSSource | HackerNewsSource | XSource)
                ├── LLMAdapter      (ClaudeAdapter | OpenAIAdapter | GeminiAdapter | LiteLLMAdapter)
                └── DeliveryAdapter (SlackAdapter | TeamsAdapter | GoogleChatAdapter | EmailAdapter)
```

Each layer is an abstract base class resolved by name through a registry — add a provider by implementing the interface and registering it, from your own package via the `dailyscout.llm`, `dailyscout.delivery` or `dailyscout.sources` entry-point groups. No change to `pipeline.py` is needed (ADR-0010).

## Quick Start

> **Using an AI agent?** Ask it to follow [Set up Daily Scout with your agent](docs/mkdocs/guides/agent-setup.md): it interviews you, writes and checks the configuration, keeps your secrets out of files, and shows you a dry run before anything is delivered.

### 1. Install

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) if you haven't already:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then sync the project (creates a virtualenv and installs all dependencies):

```bash
uv sync
```

Optional providers and features are extras: `--extra openai`, `--extra gemini`, `--extra litellm`, `--extra fulltext` for article text, and `--extra mcp` for the MCP server.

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

**Optional sources** — only if you use them:

```bash
export SUBSTACK_SID=...      # your substack.sid cookie, to read paid Substack posts in full
export X_BEARER_TOKEN=...    # X's official API, with "x" among the sources (paid)
export GOOGLE_API_KEY=...    # Gemini, also used to watch YouTube videos when that is on
```

Secrets are only ever read from the environment; `dailyscout check` lists the ones your configuration needs.

### 4. Run

```bash
uv run dailyscout check      # validate config.json, list the variables it needs
uv run dailyscout run --dry-run --verbose   # list what would pass the filter; nothing is delivered
uv run dailyscout run        # fetch, filter, summarise, deliver
uv run dailyscout discover https://example.substack.com   # find a page's feed for your feed file
uv run dailyscout report     # what was delivered over the last 30 days
uv run dailyscout cost       # what the last 30 days cost, at your prices
uv run dailyscout prices suggest   # current prices for your models, to check and paste
uv run dailyscout kb build   # update the knowledge base from delivered articles
uv run dailyscout kb ask "What has Acme done lately?"   # a cited answer from it
```

Run it once a day — from cron, a systemd timer, Docker or GitHub Actions — even with a weekly or monthly schedule; see [Scheduled runs](docs/mkdocs/guides/scheduled-runs.md).

## Configuration

`config.json` overrides any key in the built-in defaults. The keys most people set:

| Key | Default | Description |
|-----|---------|-------------|
| `source` | `rss` | `rss`, `hackernews`, `x`, `papers`, or a list such as `["rss", "papers"]` to combine them |
| `feed_path` | bundled feeds | Your own feed file: newsletters, YouTube channels, blogs |
| `profile` | _(unset)_ | Who is reading: `role`, `sector`, `region`, `interests`, `ignore`, `watch` |
| `llm_provider` | `claude` | LLM backend: `claude` / `openai` / `gemini` / `litellm` |
| `model` | `claude-sonnet-4-20250514` | Model ID (provider-specific) |
| `model_filter`, `model_summarize` | `model` | A cheaper model for scoring, a stronger one for summaries |
| `delivery_platform` | `slack` | Delivery target: `slack` / `teams` / `googlechat` / `email` |
| `delivery_schedule` | `daily` | `daily`, `weekly` (on `delivery_weekday`) or `monthly` (on `delivery_day`) |
| `top_n_stories` | `10` | Max articles in digest |
| `hours_back` | `24` | Fetch window in hours |
| `min_relevance_score` | `5` | Minimum score (0–10) to include |
| `fetch_article_text` | `false` | Summarise the digest's articles from their own text (needs the `fulltext` extra) |
| `store_path` | `$XDG_DATA_HOME/dailyscout/articles.db` | Where delivered articles are remembered; keep it between scheduled runs |
| `retention_days` | `365` | How long delivered articles and their text are remembered, and how far back `report` can see |
| `kb_path` | beside `store_path` | Where `kb build` writes the knowledge base |
| `prices` | _(unset)_ | Your prices per million tokens per model, and per paid source, so runs state what they cost; `dailyscout prices suggest` proposes the model prices |

A default set of feeds ships with the package; point `feed_path` at your own JSON file to replace it. Every key — batching, retries, YouTube video analysis, X limits and budget, and the rest — is listed in the [configuration reference](docs/mkdocs/reference/configuration.md), and `dailyscout check` validates a config without running anything.

## Documentation

- [Quickstart](docs/mkdocs/getting-started/quickstart.md)
- [Set up with your agent](docs/mkdocs/guides/agent-setup.md) — let an AI agent interview you and write the configuration
- [Substack, YouTube, blogs and X](docs/mkdocs/guides/sources.md)
- [Research papers](docs/mkdocs/guides/research-papers.md)
- [Scheduled runs](docs/mkdocs/guides/scheduled-runs.md) — daily, weekly or monthly delivery
- [Knowledge base](docs/mkdocs/guides/knowledge-base.md)
- [Research assistant](docs/mkdocs/guides/research-assistant.md) — follow a field, ask about trends and regions
- [Feed collections](docs/mkdocs/guides/feed-collections.md) — checked feeds for health AI, health regulation and veterinary medicine
- [Docker deployment](docs/mkdocs/guides/docker-deployment.md)
- [Configuration reference](docs/mkdocs/reference/configuration.md) and [CLI reference](docs/mkdocs/reference/cli.md)
- Writing your own [LLM](docs/mkdocs/guides/custom-llm-adapter.md), [delivery](docs/mkdocs/guides/custom-delivery-adapter.md) or [source](docs/mkdocs/guides/custom-source-adapter.md) adapter
- [Architecture decision records](docs/adr/README.md)

The documentation site at [vedoma.github.io/dailyscout](https://vedoma.github.io/dailyscout/) is published from each release.

## Development

```bash
# Run tests
uv run pytest tests/ -v

# Lint
uv run ruff check src/

# Format
uv run ruff format src/

# Type-check
uv run mypy src/dailyscout/

# Check the specification
node scripts/spec-lint.mjs
```

Work is spec-driven: behaviour is specified in [`docs/spec/`](docs/spec/) before it is built. See [CONTRIBUTING.md](./CONTRIBUTING.md).

## License

Apache 2.0 — see [LICENSE](./LICENSE).

# Quickstart

Get Daily Scout running in under five minutes.

## Prerequisites

- **Python 3.11+** (check with `python --version`)
- **[uv](https://docs.astral.sh/uv/)** — fast Python package manager

## Install

Clone the repository and sync dependencies:

```bash
git clone https://github.com/Vedoma/dailyscout.git
cd dailyscout
uv sync
```

By default only the Anthropic (Claude) adapter is installed. Add optional extras for other
LLM providers:

```bash
uv sync --extra openai    # OpenAI GPT models
uv sync --extra gemini    # Google Gemini models
uv sync --extra litellm   # LiteLLM (Ollama, Groq, and 100+ providers)
```

To have summaries written from each article's own text rather than its feed teaser, add
`uv sync --extra fulltext` and see [Article text](../reference/configuration.md#article-text).

## Scaffold your config

Run the built-in `init` command to create a starter `config.json` in the current directory:

```bash
uv run dailyscout init
```

This creates a `config.json` with built-in defaults. Open it and set at least the three
required keys:

```json
{
  "llm_provider": "claude",
  "model": "claude-sonnet-4-20250514",
  "delivery_platform": "slack"
}
```

!!! note "API keys are never stored in config.json"
    All secrets are read from environment variables at runtime. See the
    [Environment variables](../reference/configuration.md#environment-variables) table for the
    full list.

Export your API key for the chosen provider:

```bash
# Anthropic / Claude
export ANTHROPIC_API_KEY="sk-ant-..."

# Slack webhook (default delivery platform)
export SLACK_WEBHOOK_URL="https://hooks.slack.com/services/..."
```

## First dry run

A dry run fetches and filters articles but skips delivery — ideal for verifying your setup
without posting anything to Slack or Teams:

```bash
uv run dailyscout run --dry-run --verbose
```

What happens at each stage:

| Stage | What you see |
|---|---|
| **Fetch** | `INFO Fetching articles from N feeds` — RSS feeds are fetched in parallel |
| **Filter** | `INFO Filtering N articles in batches of 5` — LLM scores each article for relevance |
| **Output** | `[dry-run] N articles passed filtering:` — filtered article titles printed to stdout |

!!! tip "Tip: skip delivery in CI"
    Use `--dry-run` in pull-request workflows to verify the pipeline end-to-end without
    posting noise to your team channels.

Once you are satisfied with the results, run without `--dry-run` to deliver:

```bash
uv run dailyscout run --verbose
```

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `ANTHROPIC_API_KEY not set` | API key env var is missing | `export ANTHROPIC_API_KEY="..."` |
| `No articles found. Exiting.` | All RSS feeds returned empty or timed out | Check network access; try again after a few minutes |
| `No relevant articles after filtering.` | `min_relevance_score` is too high, or `user_context` is too narrow | Lower `min_relevance_score` (default: 5) or broaden `user_context.focus` |
| `429 / rate limit error` | Free-tier API rate limit hit | Increase `batch_sleep_seconds` (e.g. `2.0` for Groq) |
| `ModuleNotFoundError: No module named 'openai'` | Optional extra not installed | `uv sync --extra openai` (or `gemini` / `litellm`) |
| `SLACK_WEBHOOK_URL not set` | Webhook env var missing | `export SLACK_WEBHOOK_URL="https://hooks.slack.com/..."` |

!!! warning "Free-tier rate limits"
    When using Groq's free tier, set `batch_sleep_seconds: 2.0` in your `config.json` to
    avoid hitting per-minute token limits. For local Ollama, set it to `0.0`.

## Next steps

- [Configuration reference](../reference/configuration.md) — all config keys, LLM and delivery
  provider examples
- [CLI reference](../reference/cli.md) — full flag documentation and cron/CI usage
- [Custom LLM adapter](../guides/custom-llm-adapter.md) — plug in your own model provider

# Quickstart

Get Daily Scout running in under five minutes.

!!! tip "Using an AI agent?"
    Ask it to follow [Set up Daily Scout with your agent](../guides/agent-setup.md) instead.
    It asks what you follow, writes and checks the configuration, and shows you a dry run
    before anything is delivered.

## Prerequisites

- **Python 3.11+** (check with `python --version`)
- **[uv](https://docs.astral.sh/uv/)** (recommended) or pip

## Install

=== "uv"

    ```bash
    uv tool install dailyscout
    ```

    `uv tool` puts the `dailyscout` command on your path, in an environment of its own.

=== "pip"

    ```bash
    pip install dailyscout
    ```

    Use a virtual environment, or `pipx install dailyscout`.

=== "From source"

    ```bash
    git clone https://github.com/Vedoma/dailyscout.git
    cd dailyscout
    uv sync
    ```

    In a checkout, prefix each command on this page with `uv run`, for example
    `dailyscout init`.

=== "Docker"

    See [Docker deployment](../guides/docker-deployment.md). The image is published to
    `ghcr.io/vedoma/dailyscout` with every release.

Only the Anthropic (Claude) adapter is installed by default. Name the extras you need when
you install:

```bash
uv tool install "dailyscout[openai]"     # OpenAI GPT models
uv tool install "dailyscout[gemini]"     # Google Gemini models
uv tool install "dailyscout[litellm]"    # LiteLLM: Ollama, Groq and 100+ providers
```

With pip, the same works: `pip install "dailyscout[gemini]"`. To have summaries written
from each article's own text rather than its feed teaser, add the `fulltext` extra; see
[Article text](../reference/configuration.md#article-text). To query your
[knowledge base](../guides/knowledge-base.md) from another agent or editor over MCP, add
`mcp`. Several extras combine: `"dailyscout[openai,mcp]"`.

## Scaffold your config

Run the built-in `init` command to create a starter `config.json` in the current directory:

```bash
dailyscout init
```

This creates a `config.json` with built-in defaults. Open it and set at least the three
required keys:

```json
{
  "llm_provider": "claude",
  "model": "claude-sonnet-5-6",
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
dailyscout run --dry-run --verbose
```

What happens at each stage:

| Stage | What you see |
|---|---|
| **Fetch** | `INFO Fetching from EMEA sources…`, one line per feed, then `INFO Total articles fetched: N` — feeds are fetched one after another, each bounded to 30 seconds |
| **Filter** | `INFO Filtering articles with Claude…`, then `INFO Filtered to N relevant articles` — the LLM scores each article for relevance, in batches of `batch_size` |
| **Output** | `[dry-run] N articles passed filtering:` — filtered article titles printed to stdout |
| **Usage** | `INFO LLM usage: <model> — N call(s), X input / Y output tokens`, one line per model, then its cost when [prices](../reference/configuration.md#cost) are set, then `INFO Run finished in N s` |

!!! tip "Tip: skip delivery in CI"
    Use `--dry-run` in pull-request workflows to verify the pipeline end-to-end without
    posting noise to your team channels.

Once you are satisfied with the results, run without `--dry-run` to deliver:

```bash
dailyscout run --verbose
```

A full run adds `INFO Generating summaries with Claude…`, the delivery lines (for Slack,
`INFO Posting to Slack…` then `INFO Successfully posted to Slack!`) and `INFO Done!`. The
usage lines then cover both models — the scoring model's calls and the one summarising
call — which is what a scheduled run costs. Set your provider's
[prices](../reference/configuration.md#cost) and each run also states what it cost, and
`dailyscout cost` totals any past period. The articles it delivered are remembered,
so the next run will not send them again; `dailyscout report` shows what was
delivered and why.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `ANTHROPIC_API_KEY is not set, and the Claude adapter requires it.` | API key env var is missing | `export ANTHROPIC_API_KEY="..."` |
| `No articles found. Exiting.` | Every source returned nothing or failed — the log above it says which | Check network access; try again after a few minutes |
| `No new articles since the last run. Exiting.` | Everything fetched was already delivered in an earlier run | Expected on frequent runs; widen `hours_back` or wait for new articles |
| `No relevant articles after filtering.` | `min_relevance_score` is too high, or the reader `profile` is too narrow | Lower `min_relevance_score` (default: 5) or broaden `profile.interests` |
| `The model scored none of the … new article(s)` | Every request to the model failed: a retired or misspelt `model`, a key it does not accept, or an outage. The errors above it say which | Set `model` to one your provider serves today; see the [default models](../reference/configuration.md#default-models) |
| `429 / rate limit error` | Free-tier API rate limit hit | Increase `batch_sleep_seconds` (e.g. `2.0` for Groq) |
| `openai package is required for OpenAIAdapter. Install it with: …` | Optional extra not installed | Install with the extra: `uv tool install "dailyscout[openai]"` (or `gemini` / `litellm` / `fulltext` / `mcp`); in a checkout, `uv sync --extra openai` |
| `SLACK_WEBHOOK_URL not set` | Webhook env var missing | `export SLACK_WEBHOOK_URL="https://hooks.slack.com/..."` |

!!! warning "Free-tier rate limits"
    When using Groq's free tier, set `batch_sleep_seconds: 2.0` in your `config.json` to
    avoid hitting per-minute token limits. For local Ollama, set it to `0.0`.

## Next steps

- [How it works](../concepts/how-it-works.md): each step of a run, the knowledge base and
  research answers, with diagrams
- [Configuration reference](../reference/configuration.md) — all config keys, LLM and delivery
  provider examples
- [CLI reference](../reference/cli.md) — full flag documentation and cron/CI usage
- [Substack, YouTube, blogs and X](../guides/sources.md) — add newsletters, channels, blogs
  and X accounts
- [Scheduled runs](../guides/scheduled-runs.md) — run it every day, and get the digest daily,
  weekly or monthly
- [Knowledge base](../guides/knowledge-base.md) — turn what was delivered into linked pages
  you can ask questions of
- [Research assistant](../guides/research-assistant.md) — follow a field, and ask about
  trends and regions
- [Custom LLM adapter](../guides/custom-llm-adapter.md) — plug in your own model provider

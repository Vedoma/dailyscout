# Configuration Reference

Daily Scout uses a JSON config file for all pipeline settings.

## Config loading order

1. **Built-in defaults** — hardcoded in `_DEFAULT_CONFIG` (always present)
2. **`config.json`** — user overrides shallow-merged onto defaults
3. **Environment variables** — secrets only (API keys, webhook URLs)

The config path is resolved as:

1. `--config` CLI flag (explicit path)
2. `DAILYSCOUT_CONFIG` environment variable
3. `config.json` in the project root

Use `dailyscout init` to scaffold a starter `config.json` from the built-in defaults.

## Configuration keys

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `llm_provider` | string | `"claude"` | LLM backend: `"claude"`, `"openai"`, `"gemini"`, or `"litellm"` |
| `model` | string | `"claude-sonnet-4-20250514"` | Default model for both filtering and summarization |
| `model_filter` | string | _(falls back to `model`)_ | Model override for the filtering/scoring step |
| `model_summarize` | string | _(falls back to `model`)_ | Model override for the summarization step |
| `delivery_platform` | string | `"slack"` | Delivery target: `"slack"`, `"teams"`, `"googlechat"`, or `"email"` |
| `top_n_stories` | int | `10` | Maximum articles in the final digest |
| `hours_back` | int | `24` | Only include articles published within this many hours |
| `min_relevance_score` | int | `5` | Minimum LLM-assigned score (0–10) to keep an article |
| `batch_size` | int | `5` | Articles per LLM filtering batch |
| `entries_per_feed` | int | `20` | Maximum entries to read from each RSS feed |
| `retry_max_attempts` | int | `3` | Number of LLM API call attempts before giving up |
| `batch_sleep_seconds` | float | `1.0` | Seconds to sleep between filter batches (increase for rate-limited APIs) |

## LLM providers

=== "Claude"

    ```json
    {
      "llm_provider": "claude",
      "model": "claude-sonnet-4-20250514"
    }
    ```

    Requires `ANTHROPIC_API_KEY` environment variable.

=== "OpenAI"

    ```json
    {
      "llm_provider": "openai",
      "model": "gpt-4o"
    }
    ```

    Requires `OPENAI_API_KEY` environment variable.
    Install with: `uv sync --extra openai`

=== "Gemini"

    ```json
    {
      "llm_provider": "gemini",
      "model": "gemini-2.0-flash"
    }
    ```

    Requires `GOOGLE_API_KEY` environment variable.
    Install with: `uv sync --extra gemini`

=== "LiteLLM (Ollama)"

    ```json
    {
      "llm_provider": "litellm",
      "model_filter": "ollama/llama3.2",
      "model_summarize": "ollama/mistral",
      "batch_sleep_seconds": 0.0
    }
    ```

    No API key needed. Install [Ollama](https://ollama.com) and pull models:
    `ollama pull llama3.2 mistral`

    Install with: `uv sync --extra litellm`

=== "LiteLLM (Groq)"

    ```json
    {
      "llm_provider": "litellm",
      "model_filter": "groq/llama-3.1-8b-instant",
      "model_summarize": "groq/llama-3.3-70b-versatile",
      "batch_sleep_seconds": 2.0
    }
    ```

    Requires `GROQ_API_KEY` from [console.groq.com](https://console.groq.com).
    Install with: `uv sync --extra litellm`

## Delivery platforms

=== "Slack"

    ```json
    {
      "delivery_platform": "slack"
    }
    ```

    Requires `SLACK_WEBHOOK_URL` environment variable.
    Uses [Block Kit](https://api.slack.com/block-kit) formatting with category sections and region emoji.

=== "Microsoft Teams"

    ```json
    {
      "delivery_platform": "teams"
    }
    ```

    Requires `TEAMS_WEBHOOK_URL` environment variable.
    Uses [Adaptive Card v1.4](https://adaptivecards.io/) formatting.

=== "Google Chat"

    ```json
    {
      "delivery_platform": "googlechat"
    }
    ```

    Requires `GOOGLE_CHAT_WEBHOOK_URL` environment variable.
    Uses simple text formatting with bold markup and inline links.

=== "Email"

    ```json
    {
      "delivery_platform": "email"
    }
    ```

    Requires multiple environment variables — see [Environment variables](#environment-variables).
    Sends multipart email with both plain-text and HTML renderings.

## Model routing

You can use different models for filtering (cheap, fast) and summarization (capable, quality):

```json
{
  "model": "claude-sonnet-4-20250514",
  "model_filter": "claude-haiku-4-5-20251001",
  "model_summarize": "claude-sonnet-4-20250514"
}
```

The fallback chain for each task is:

```
model_filter / model_summarize  →  model  →  adapter hardcoded default
```

This can reduce LLM costs by 60–70% when using a smaller model for the classification step. See [ADR-0006](../adr/0006-per-task-model-routing.md) for the design rationale.

## User context

Customise scoring and summarization for your specific industry:

```json
{
  "user_context": {
    "industry": "augmented reality hardware",
    "region": "Europe",
    "focus": "competitor moves, supply chain shifts, new entrants, patent filings"
  }
}
```

| Field | Default (when omitted) | Effect |
|-------|----------------------|--------|
| `industry` | `"tech"` | Tailors the LLM scoring persona to your sector |
| `region` | `"global"` | Prioritises articles relevant to this geographic area |
| `focus` | `"market shifts, emerging tech, competitive signals"` | Tells the LLM what types of news to score highly |

When `user_context` is omitted entirely, the default European tech newsletter prompts are used.

## Environment variables

| Variable | Required when | Description |
|----------|-------------|-------------|
| `ANTHROPIC_API_KEY` | `llm_provider=claude` | Anthropic API key |
| `OPENAI_API_KEY` | `llm_provider=openai` | OpenAI API key |
| `GOOGLE_API_KEY` | `llm_provider=gemini` | Google AI API key |
| `SLACK_WEBHOOK_URL` | `delivery_platform=slack` | Slack Incoming Webhook URL |
| `TEAMS_WEBHOOK_URL` | `delivery_platform=teams` | Teams Incoming Webhook URL |
| `GOOGLE_CHAT_WEBHOOK_URL` | `delivery_platform=googlechat` | Google Chat Webhook URL |
| `EMAIL_SMTP_HOST` | `delivery_platform=email` | SMTP server hostname |
| `EMAIL_SMTP_PORT` | `delivery_platform=email` | SMTP port (default: `587`) |
| `EMAIL_USERNAME` | `delivery_platform=email` | SMTP authentication username |
| `EMAIL_PASSWORD` | `delivery_platform=email` | SMTP authentication password |
| `EMAIL_FROM` | `delivery_platform=email` | Sender email address |
| `EMAIL_TO` | `delivery_platform=email` | Recipient(s), comma-separated |
| `DAILYSCOUT_CONFIG` | _(optional)_ | Override config file path |

!!! warning "Never commit secrets"
    API keys and webhook URLs should only be set as environment variables. Never put them in `config.json`.

## Feed sources

Article sources are defined in `feeds/default.json`, organized by region:

```json
{
  "EMEA": [
    {
      "name": "TechEU",
      "url": "https://tech.eu/feed",
      "description": "European tech startup news"
    }
  ],
  "APAC": [ ... ],
  "US/NORAM": [ ... ]
}
```

Each feed entry requires:

| Field | Description |
|-------|-------------|
| `name` | Human-readable feed name (shown in the digest) |
| `url` | RSS/Atom feed URL |
| `description` | Short description (for documentation only) |

The default file includes 25 feeds across 3 regions. Edit it to add or remove feeds for your use case.

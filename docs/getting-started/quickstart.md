# Quickstart

Get Daily Scout running in under 5 minutes.

## Prerequisites

- **Python 3.11+**
- **[uv](https://docs.astral.sh/uv/)** — fast Python package manager

## Install

```bash
git clone https://github.com/Vedoma/dailyscout.git
cd dailyscout
uv sync
```

The base install includes the Claude (Anthropic) adapter. For other LLM providers, add the relevant extra:

```bash
uv sync --extra openai    # OpenAI GPT models
uv sync --extra gemini    # Google Gemini models
uv sync --extra litellm   # LiteLLM (100+ providers, including Ollama and Groq)
```

You can combine extras: `uv sync --extra openai --extra litellm`.

## Scaffold a config file

```bash
dailyscout init
```

This creates `config.json` in the current directory with built-in defaults. The command is idempotent — it won't overwrite an existing file.

## Minimal configuration

Edit `config.json` with your LLM provider and set the corresponding API key:

=== "Claude (default)"

    ```json
    {
      "llm_provider": "claude",
      "model": "claude-sonnet-4-20250514"
    }
    ```

    ```bash
    export ANTHROPIC_API_KEY="sk-ant-..."
    ```

=== "OpenAI"

    ```json
    {
      "llm_provider": "openai",
      "model": "gpt-4o"
    }
    ```

    ```bash
    export OPENAI_API_KEY="sk-..."
    ```

=== "Gemini"

    ```json
    {
      "llm_provider": "gemini",
      "model": "gemini-2.0-flash"
    }
    ```

    ```bash
    export GOOGLE_API_KEY="AI..."
    ```

=== "LiteLLM (Ollama — free, local)"

    ```json
    {
      "llm_provider": "litellm",
      "model": "ollama/llama3.2",
      "batch_sleep_seconds": 0.0
    }
    ```

    No API key needed. Install [Ollama](https://ollama.com) and run `ollama pull llama3.2`.

## First dry run

Run the pipeline without delivering to any platform:

```bash
dailyscout run --dry-run --verbose
```

This executes the full pipeline up to (but not including) delivery:

| Stage | What happens |
|-------|-------------|
| **Fetch** | Pulls articles from all RSS feeds in `feeds/default.json` |
| **Filter** | Sends articles to the LLM in batches for scoring and categorization |
| **Output** | Prints filtered articles to stdout with their categories |

A successful dry run looks like:

```
[dry-run] 8 articles passed filtering:
  [Tech] AI startup raises $50M Series B
  [Business] European fintech merger announced
  ...
```

## Next steps

- Set up a [delivery platform](../reference/configuration.md#delivery-platforms) (Slack, Teams, Google Chat, or Email)
- Customise [model routing](../reference/configuration.md#model-routing) to use a cheap model for filtering
- Tailor scoring with [user context](../reference/configuration.md#user-context)
- Run on a schedule with [cron / GitHub Actions](../reference/cli.md#cicd-usage)

## Troubleshooting

| Problem | Cause | Fix |
|---------|-------|-----|
| `ANTHROPIC_API_KEY not set` | Missing environment variable | `export ANTHROPIC_API_KEY="your-key"` |
| `OPENAI_API_KEY not set` | Wrong `llm_provider` or missing key | Check `llm_provider` in config matches your env var |
| `No articles found. Exiting.` | Feeds unreachable or all articles older than `hours_back` | Increase `hours_back` or check network connectivity |
| `No relevant articles after filtering.` | LLM scored everything below threshold | Lower `min_relevance_score` (default: 5) |
| `ImportError: openai package is required` | Optional dependency not installed | `uv sync --extra openai` (or `gemini` / `litellm`) |
| `LLM filtering failed for batch` | API rate limit or transient error | Increase `batch_sleep_seconds` or `retry_max_attempts` |

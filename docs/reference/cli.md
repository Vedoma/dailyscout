# CLI Reference

Daily Scout provides a `dailyscout` command-line tool with two subcommands.

## `dailyscout run`

Execute the full pipeline: fetch → filter → summarise → deliver.

```
dailyscout run [OPTIONS]
```

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--config PATH` | string | _(see resolution below)_ | Path to config JSON file |
| `--dry-run` | flag | `False` | Fetch and filter only — skip delivery, print results to stdout |
| `--verbose` | flag | `False` | Set log level to `DEBUG` for detailed output |

### Config resolution order

1. `--config` flag (explicit path)
2. `DAILYSCOUT_CONFIG` environment variable
3. `config.json` in the project root
4. Built-in defaults (if no file is found)

### Exit codes

| Code | Meaning |
|------|---------|
| `0` | Success — digest delivered (or dry-run completed) |
| `1` | Failure — missing API key, no articles found, delivery error, etc. |

## `dailyscout init`

Scaffold a starter `config.json` in the current directory.

```
dailyscout init
```

- Writes the built-in `_DEFAULT_CONFIG` as formatted JSON
- **Idempotent** — skips if `config.json` already exists
- Does not copy `config.example.json`; the built-in defaults are the single source of truth

## Common use cases

### Dry run with verbose logging

```bash
dailyscout run --dry-run --verbose
```

Useful for testing your config without sending to any delivery platform. Shows detailed logs including each batch sent to the LLM.

### Custom config file

```bash
dailyscout run --config ~/my-team-config.json
```

### CI/CD usage

Set the config path via environment variable for cron jobs or CI pipelines:

```bash
export DAILYSCOUT_CONFIG="/etc/dailyscout/config.json"
export ANTHROPIC_API_KEY="sk-ant-..."
export SLACK_WEBHOOK_URL="https://hooks.slack.com/..."
dailyscout run
```

#### GitHub Actions example

```yaml
name: Daily Digest
on:
  schedule:
    - cron: "0 7 * * 1-5"  # weekdays at 07:00 UTC

jobs:
  digest:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Install uv
        uses: astral-sh/setup-uv@v5
        with:
          version: "latest"

      - name: Install dependencies
        run: uv sync

      - name: Run Daily Scout
        env:
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
          SLACK_WEBHOOK_URL: ${{ secrets.SLACK_WEBHOOK_URL }}
        run: uv run dailyscout run
```

!!! tip "Use repository secrets"
    Store `ANTHROPIC_API_KEY` and `SLACK_WEBHOOK_URL` (or your provider/platform equivalents) as [GitHub Actions secrets](https://docs.github.com/en/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions), not in the workflow file.

### Local Ollama (zero-cost)

```bash
uv sync --extra litellm
cat > config.json << 'EOF'
{
  "llm_provider": "litellm",
  "model_filter": "ollama/llama3.2",
  "model_summarize": "ollama/mistral",
  "batch_sleep_seconds": 0.0
}
EOF
dailyscout run --dry-run --verbose
```

Requires [Ollama](https://ollama.com) running locally with models pulled: `ollama pull llama3.2 mistral`.

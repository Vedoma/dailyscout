# CLI Reference

Daily Scout is invoked via the `dailyscout` command, which is installed as a script entry-point
when you run `uv sync`.

```
Usage: dailyscout [OPTIONS] COMMAND [ARGS]...

  Daily Scout — reads ahead, reports back.

Options:
  --help  Show this message and exit.

Commands:
  check     Validate a config file without running the pipeline.
  cost      Show what Daily Scout cost over a past period, at your prices.
  discover  Find the RSS or Atom feeds a page announces, as feed-file entries.
  impact    Show what has affected your stakes, and what was checked.
  init      Scaffold a starter config.json in the current directory.
  kb        Build, ask and serve the knowledge base of what has been delivered.
  prices    Prices for the models you use, so each run states its cost.
  report    Report what was delivered over a past period.
  run       Execute the full pipeline: fetch → filter → summarise → deliver.
  validate  Alias for check.
```

## `dailyscout run`

Execute the full pipeline: fetch articles from RSS feeds, filter by relevance using an LLM,
generate summaries, and deliver the digest to the configured platform.

```
Usage: dailyscout run [OPTIONS]

  Execute the full pipeline: fetch → filter → summarise → deliver.

Options:
  --config TEXT  Path to config file.
  --dry-run      Fetch + filter only, skip delivery.
  --verbose      Set log level to DEBUG.
  --help         Show this message and exit.
```

### Options

| Flag | Type | Description |
|---|---|---|
| `--config PATH` | string | Path to a `config.json` file. Takes precedence over the `DAILYSCOUT_CONFIG` environment variable and over `config.json` in the current working directory (see note below). |
| `--dry-run` | flag | Run fetch and filter stages only. Prints filtered article titles to stdout and exits — no delivery call is made. With [`stakes`](configuration.md) set, it also judges the news against them and prints what would be sent now as an alert, and what would wait for the digest. |
| `--verbose` | flag | Set the log level to `DEBUG`. Daily Scout itself emits little at that level, so the extra output comes mostly from libraries, such as the HTTP client. It can include the whole requests sent to your model, with your reader profile and the articles in them, so keep a verbose log private. With [`stakes`](configuration.md) set, that output stays off. |
| `--help` | flag | Show usage and exit. |

!!! note "Config file resolution order"
    1. `--config PATH` (CLI flag) takes highest precedence
    2. `DAILYSCOUT_CONFIG` environment variable
    3. `config.json` in the current working directory (default)
    4. Built-in defaults (no file needed)

### Exit codes

| Code | Meaning |
|---|---|
| `0` | Pipeline completed successfully; digest delivered (or dry-run printed). With a weekly or monthly schedule, also a run that only collected, or found nothing new. |
| `1` | An error occurred — missing API key, no articles found, LLM failure, or delivery failure. Details are logged to stderr. With a weekly or monthly schedule, finding no articles is not an error. |

With [`stakes`](../guides/stakes.md) set, a run that looked and found nothing for you exits `0`,
and sends a note of what it checked when a digest is due. It exits `1` when it could not look:
when no source answered, or the model scored none of the new articles or judged none of those
that may concern a stake. If a script of yours
takes `1` to mean *nothing new*, adapt it before you add stakes.

With a weekly or monthly [delivery schedule](configuration.md#delivery-schedule), `run`
collects on every run and delivers only when a delivery is due; its log says how many
articles it collected and when the next delivery is. A dry run prints what would be
collected and keeps nothing.

## `dailyscout init`

Scaffold a starter `config.json` in the current directory.

```
Usage: dailyscout init [OPTIONS]

  Scaffold a starter config file in the current directory.

Options:
  --help  Show this message and exit.
```

The command writes a `config.json` populated with built-in defaults to `./config.json`. If a
`config.json` already exists the command prints a message and exits without modifying the file
— it is safe to run multiple times.

!!! tip "`init` versus `config.example.json`"
    They are not interchangeable. `init` writes only the keys that have built-in defaults, so
    the file is minimal and every value in it is one you could have omitted.
    `config.example.json` is an annotated template that also shows optional keys — model
    routing, the reader `profile`, delivery platform — with explanatory `_`-prefixed comment keys,
    which are ignored when the config is loaded. Start from the example if you want to see
    what is configurable; start from `init` if you only want the defaults written down.

    ```bash
    cp config.example.json config.json
    ```

## `dailyscout check`

Validate a config file without running the pipeline. `dailyscout validate` is an alias.

```
Usage: dailyscout check [OPTIONS]

Options:
  --config TEXT  Path to config file.
```

Reports **every** problem at once — wrong types, out-of-range values, empty strings, unknown
adapter names — so you can fix a config in one pass. On success it lists the environment
variables the configuration will need:

```
✓ config.json is valid.

Environment variables this configuration requires:
  llm:claude               ANTHROPIC_API_KEY            [set]
  delivery:slack           SLACK_WEBHOOK_URL            [NOT SET]
```

It makes no network call and never reads or prints a credential value — only whether each
name is set — so the output is safe to paste into an issue. Exits `1` if the config is invalid.

## `dailyscout report`

Report what was delivered over a past period, from stored history.

```
Usage: dailyscout report [OPTIONS]

Options:
  --config TEXT  Path to config file.
  --since TEXT   How far back to report: 7d, 2w, 3m. Default 30d.
  --with-text    Show each article's stored text below its summary.
```

Prints a Markdown report to stdout, so it pipes into a file or a pager:

```bash
uv run dailyscout report --since 2w > report.md
```

With a weekly or monthly [delivery schedule](configuration.md#delivery-schedule), the report
also lists the articles collected in the period that no digest held, marked *collected, not
delivered*, and its header counts them apart.

It contacts no feed, delivers nothing, and leaves stored history untouched. A period in which
nothing was delivered is a successful answer and exits `0`. If the window reaches further
back than `retention_days` keeps, the report covers what is retained and says so, rather than
silently understating the period. `m` means 30 days.

`--with-text` adds each article's stored text below its summary, quoted and escaped, so you
can read the post itself; see
[Reading the full text later](../guides/sources.md#reading-the-full-text-later).

## `dailyscout impact`

Show what has affected your [stakes](../guides/stakes.md), from what past runs recorded. It calls
no model, so it costs nothing and needs no key.

```
Usage: dailyscout impact [OPTIONS]

Options:
  --stake TEXT              Only this stake, by its name.
  --since TEXT              How far back: 30d, 12w, 6m. Default 90d.
  --near-misses             List the articles that seemed to concern a stake
                            and were set aside.
  --format [text|markdown]  Plain text (default), or Markdown to keep.
  --config TEXT             Path to config file.
```

```
What affected your stakes, 2026-10-01 to 2026-12-30

Clinic app in Germany
  2026-12-28  Direct impact: The app needs a certificate before it can launch.
    “Clinic software now needs a certificate before it is sold.”
    - Agency tightens rules for clinic software (Example News)
      https://example.org/rules
    Also reported on 2026-12-29:
      - What the new certificate means (Example Journal)
        https://example.org/certificate

Checked since 1 October, 00:00 UTC: 9,412 new articles from 46 of 46 sources, in 2,160
runs. 31 came close to a stake; to read them: dailyscout impact --near-misses.
```

A stake that has ended, or that you removed, can still be asked about with `--stake`.
`--near-misses` shows each article that seemed to concern a stake and was judged not to affect
it, with the reason. If one of them should have been reported, describe the stake more
precisely: add what it depends on, or what would change your plan. A window without results
exits `0`; a stake that was never set or recorded exits `1` and names those that were.

## `dailyscout discover`

Find the feeds a page announces, so you can add a blog, a Substack publication or a YouTube
channel to your feed file.

```
Usage: dailyscout discover URL
```

```bash
uv run dailyscout discover https://www.platformer.news/
```

It prints a JSON list of feed-file entries (`name`, `url`, `description`). It reads one page,
with the same time and size limits as a feed, and writes nothing. A feed's own address is
reported as itself, and a YouTube `/channel/UC…` address is turned into the channel's feed
without a request. A page that announces no feed exits `1`. A YouTube `@handle` often shows
a consent page instead of the channel, so use the channel's `/channel/` address; see
[YouTube](../guides/sources.md#youtube).

For an X profile, such as `https://x.com/acme`, it looks the account up instead, with
`X_BEARER_TOKEN`, and prints the `{"username", "id"}` entry for `x.accounts`. The lookup is
one paid read on X, and it says so. See [X](../guides/sources.md#x).

## `dailyscout cost`

Show what Daily Scout cost over a past period, at your [prices](configuration.md#cost).

```
Usage: dailyscout cost [OPTIONS]

Options:
  --config TEXT  Path to config file.
  --since TEXT   How far back to cost: 7d, 2w, 3m. Default 30d.
```

```
Daily Scout cost: 2026-11-04 to 2026-12-04

Total: 1.4373 USD

By model:
  claude-sonnet-5-6: 93 call(s), 412,000 input / 61,000 output tokens — 1.4340 USD
  claude-haiku-5-5: 4 call(s), 21,000 input / 2,400 output tokens — 0.0033 USD

By command:
  run: 1.2520 USD
  kb build: 0.1640 USD
  kb ask: 0.0213 USD

Average per day: 0.0728 USD over 30 day(s).
A 30-day month at that average: 2.1840 USD.
```

It reads the usage that `run`, `kb build` and `kb ask` kept in the store, and costs it at the
prices configured now. A paid source such as X is listed under `By source:` with its units
(`post_read`), priced from `prices.sources`. A model without a price is shown as `no price` and left out of the
totals; with no `prices` at all, only tokens are shown. The average is over the days since
the period's first entry. The period works as for `report`, including the notice when it
reaches past `retention_days`. A period with no usage exits `0`.

## `dailyscout prices suggest`

Suggest [prices](configuration.md#cost) for the models in your configuration, from
LiteLLM's public price list.

```
Usage: dailyscout prices suggest [OPTIONS]

Options:
  --config TEXT  Path to config file.
```

```
Suggested prices from LiteLLM's community price list
(https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json, read 2026-12-09 21:50 UTC).
Check them against your provider's pricing page before you paste them.

"prices": {
  "currency": "USD",
  "models": {
    "claude-haiku-5-5":  {"input": 0.1, "output": 0.5},
    "claude-sonnet-5-5": {"input": 2, "output": 10}
  }
}

Merge it into your prices: models and sources not listed here keep theirs.
! claude-haiku-5-5: the list prices prompts above 100K tokens higher; this is the base rate.
! claude-sonnet-5-5: you set input 3, output 15; the list says 2, 10.
```

The figures above are an example of the output, not current prices.

- **Which models:** `model_filter` and `model_summarize`, each falling back to `model`, as
  `check` counts them.
- **Which entry:** the list prices a model once per host, so only your `llm_provider`'s own
  entry is used (`claude` is the list's `anthropic`, and Gemini is AI Studio's
  `gemini/…`, not Vertex AI). With `litellm`, your model name is looked up as LiteLLM
  names it, Bedrock and Vertex AI included.
- **What is shown:** prices per million tokens in US dollars, the base rate only. A
  `!` line names each model the list does not know, each price you set that differs, each
  model that costs more on long prompts, and a `currency` other than `USD`, which is not
  converted.
- **What it never does:** write your configuration, or keep a copy of the list. No other
  command reads the list, so runs still make no request for prices.

It needs access to `raw.githubusercontent.com`. A list that cannot be read exits `1` with
the reason; a list that knows none of your models exits `0` and says so.

## `dailyscout kb build`

Build or update the [knowledge base](../guides/knowledge-base.md) from delivered articles,
and with `kb_scope: "kept"` from the relevant articles runs kept for it.

```
Usage: dailyscout kb build [OPTIONS]

Options:
  --config TEXT  Path to config file.
  --verbose      Set log level to DEBUG.
```

Sends each delivered article not yet extracted to the scoring model, at most
`kb_max_articles_per_build` per build, then writes every page from the store into
`kb_path`. With nothing new to extract it calls no model and needs no credentials.
`dailyscout run` never runs it.

| Exit code | Meaning |
| --- | --- |
| `0` | Built, or nothing delivered yet to build from |
| `1` | Invalid configuration; the store or provider cannot be used, or does not support the knowledge base; a file the build did not write is where a page would go; or no new article could be extracted |
| `2` | Command-line usage error |

## `dailyscout kb ask`

Answer a question from the [knowledge base](../guides/knowledge-base.md#asking-it-a-question),
citing the articles each sentence and suggestion comes from.

```
Usage: dailyscout kb ask [OPTIONS] QUESTION

Options:
  --format [text|markdown]  Plain text (default), or Markdown to keep the
                            answer.
  --config TEXT             Path to config file.
  --verbose                 Set log level to DEBUG.
```

Plans the search with one small call to your scoring model (unless `kb_ask_plan` is
`false`), picks at most `kb_ask_max_articles` stored articles, recent ones first and a share
for each region the question names, and asks your summarising model once, from those
alone. Prints the answer in sections, then any suggestions under a label saying they are
Daily Scout's inference, then the figures it rests on, then the sources. With planning off,
a question that matches no stored article calls no model. The question is at most 500
characters.

| Exit code | Meaning |
| --- | --- |
| `0` | Answered; or nothing stored matches the question; or the matching articles do not answer it |
| `1` | No knowledge base built yet; an empty or over-long question; invalid configuration; or the store, provider or model call failed |
| `2` | Command-line usage error |

## `dailyscout kb trends`

Show which topics and organisations are rising in the
[knowledge base](../guides/knowledge-base.md#what-is-rising-trends). Calls no model.

```
Usage: dailyscout kb trends [OPTIONS]

Options:
  --since TEXT           The window to compare with the one before: 30d, 12w,
                         6m. Default 90d.
  --about TEXT           Count only the articles these words select.
  --area [europe|north america|...]
                         Count only the articles concerning this world area.
  --limit INTEGER RANGE  Most topics and organisations to list, each. Default
                         15.  [1<=x<=100]
  --config TEXT          Path to config file.
  --verbose              Set log level to DEBUG.
```

Counts, for each topic and organisation, the articles that named it in the last window and
in the one before, and lists those named by at least two recent articles, by how much they
rose, each with both counts and its three latest articles. `--area` takes Europe, North
America, Latin America and the Caribbean, Asia-Pacific, Middle East and North Africa,
Sub-Saharan Africa or Worldwide, in any case.

| Exit code | Meaning |
| --- | --- |
| `0` | Printed what rose, or that nothing has |
| `1` | No knowledge base built yet; invalid configuration; or the store cannot be used |
| `2` | Command-line usage error, an unknown area or a period it cannot read |

## `dailyscout kb serve`

Offer the knowledge base to an MCP client over stdio, read-only
([guide](../guides/knowledge-base.md#from-another-agent-or-editor-mcp)). Needs the `mcp`
extra: `pip install "dailyscout[mcp]"`.

```
Usage: dailyscout kb serve [OPTIONS]

Options:
  --config TEXT  Path to config file.
  --verbose      Set log level to DEBUG.
```

Runs until the client disconnects; logs go to stderr. Its tools are `search`, `read_page`,
`trends` and `impact`, which call no model, and `ask`.

| Exit code | Meaning |
| --- | --- |
| `0` | The client disconnected |
| `1` | The `mcp` extra is not installed, or the configuration is invalid |
| `2` | Command-line usage error |

## Common use cases

### Dry run (verify setup without delivering)

```bash
uv run dailyscout run --dry-run --verbose
```

Useful when first setting up the pipeline or after changing your `profile` — you can
inspect which articles pass filtering before they reach your team channel.

### Custom config file

```bash
uv run dailyscout run --config /etc/dailyscout/production.json
```

Useful when running multiple instances (e.g. one digest per team) from a single installation.

### CI / cron with `DAILYSCOUT_CONFIG`

Set the config path via an environment variable to avoid hardcoding paths in cron expressions
or CI workflow files:

```bash
export DAILYSCOUT_CONFIG=/etc/dailyscout/config.json
uv run dailyscout run
```

!!! warning "Persist the article store between runs"
    Daily Scout remembers what it has delivered in a SQLite file. A CI job that starts from a
    clean runner each day has no memory, and will re-deliver every article still inside the
    window. The example below is the minimal shape; the shipped
    [`daily-digest.yml.example`](https://github.com/Vedoma/dailyscout/blob/develop/.github/workflows/daily-digest.yml.example)
    caches the store between runs, and the [scheduled runs guide](../guides/scheduled-runs.md)
    covers cron, systemd and Docker.

GitHub Actions example (daily digest at 08:00 UTC), without persistence:

```yaml
name: Daily Digest

on:
  schedule:
    - cron: "0 8 * * 1-5"   # weekdays at 08:00 UTC
  workflow_dispatch:         # allow manual trigger

permissions:
  contents: read

jobs:
  digest:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false

      - name: Set up uv
        uses: astral-sh/setup-uv@v7

      - name: Install dependencies
        run: uv sync

      - name: Run digest
        env:
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
          SLACK_WEBHOOK_URL: ${{ secrets.SLACK_WEBHOOK_URL }}
        run: uv run dailyscout run
```

!!! warning "Never store secrets in config.json"
    API keys and webhook URLs must be provided via environment variables (or CI secrets),
    not written into `config.json`. See the
    [Environment variables](configuration.md#environment-variables) table.

### Using a free LLM provider locally

```bash
# Pull models with Ollama first
ollama pull llama3.2
ollama pull mistral

# Run with zero API cost
uv run dailyscout run --dry-run
```

With `config.json`:

```json
{
  "llm_provider": "litellm",
  "model_filter": "ollama/llama3.2",
  "model_summarize": "ollama/mistral",
  "batch_sleep_seconds": 0.0,
  "delivery_platform": "slack"
}
```

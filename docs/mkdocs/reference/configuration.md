# Configuration Reference

Daily Scout is configured via a `config.json` file and environment variables for secrets.

## Config loading order

Settings are resolved in this order (later entries win):

1. **Built-in defaults** — hard-coded in `src/dailyscout/config.py` (`_DEFAULT_CONFIG`)
2. **`config.json`** — user-provided file; merged over defaults
3. **Environment variables** — secrets only; never stored in the config file

Use `dailyscout init` to scaffold a starter `config.json` from the built-in defaults, or copy
`config.example.json` from the repository root for a fully annotated template.

!!! note "Config file location"
    By default Daily Scout looks for `config.json` in the current working directory — where
    `dailyscout init` writes it. Pass a custom path with `--config /path/to/config.json` or set
    the `DAILYSCOUT_CONFIG` environment variable.

## All configuration keys

| Key | Type | Default | Description |
|---|---|---|---|
| `llm_provider` | string | `"claude"` | LLM backend. One of: `claude`, `openai`, `gemini`, `litellm`. |
| `model` | string | your provider's [default model](#default-models) | Model identifier. Used as fallback when `model_filter` / `model_summarize` are not set. |
| `model_filter` | string | _(unset)_ | Model used for the relevance-filtering step. Falls back to `model` if omitted. See [Model routing](#model-routing). |
| `model_summarize` | string | _(unset)_ | Model used for summary generation. Falls back to `model` if omitted. See [Model routing](#model-routing). |
| `delivery_platform` | string | `"slack"` | Delivery backend. One of: `slack`, `teams`, `googlechat`, `email`. |
| `top_n_stories` | integer | `10` | Maximum number of articles in one delivery: the daily digest, or a weekly or monthly one. |
| `hours_back` | integer | `24` | Only consider articles published within this many hours. |
| `min_relevance_score` | integer | `5` | Articles with a relevance score below this threshold are discarded. Range 0–10. |
| `batch_size` | integer | `5` | Number of articles sent to the LLM per filter request. |
| `entries_per_feed` | integer | `20` | Maximum RSS entries to fetch per feed. |
| `retry_max_attempts` | integer | `3` | Number of attempts for a failed LLM call. Delivery is not retried. |
| `batch_sleep_seconds` | float | `1.0` | Seconds to sleep between filter batches. Increase for free-tier APIs (e.g. `2.0` for Groq). Set to `0.0` for local Ollama. |
| `profile` | object | _(unset)_ | Who is reading: articles are judged against this reader. See [Reader profile](#reader-profile). |
| `user_context` | object | _(unset)_ | **Deprecated** — use `profile`. Still read, with a warning. See [Deprecated: `user_context`](#deprecated-user_context). |
| `source` | string or list | `"rss"` | Source adapter, or a list of them to combine: `rss`, `hackernews`, or any installed source's name. See [Sources](#sources). |
| `feed_path` | string | _(unset)_ | Path to a custom feed file. Defaults to the feeds bundled with the package. `rss` only. |
| `feed_collections` | list of strings | _(unset)_ | Bundled feed collections to read: `default`, `health-ai`, `health-regulation`, `veterinary`. With `feed_path` too, both are read. `rss` only. See [Feed collections](../guides/feed-collections.md). |
| `hn_min_points` | integer | `100` | A Hacker News story needs at least this many points. `hackernews` only. |
| `hn_max_stories` | integer | `30` | At most this many Hacker News stories per run, most popular first. Range 1–1000. `hackernews` only. |
| `fetch_article_text` | boolean | `false` | Read each digest article's page and summarise from its text. Needs the `fulltext` extra. See [Article text](#article-text). |
| `article_text_max_chars` | integer | `4000` | Longest article text given to the model per article. Range 500–20000. |
| `store` | string | `"sqlite"` | Article store backend. |
| `store_path` | string | _(unset)_ | Article store location. Defaults to `$XDG_DATA_HOME/dailyscout/articles.db`, or `~/.local/share/dailyscout/articles.db`. |
| `retention_days` | integer | `365` | History older than this is pruned automatically after a successful run, with the articles' text. Also bounds how far back `dailyscout report` can see. Was 90 before article text was kept. |
| `kb_path` | string | _(unset)_ | Where `dailyscout kb build` writes the knowledge base. Defaults to a `knowledge-base` directory beside the store file. See [Knowledge base](../guides/knowledge-base.md). |
| `kb_min_mentions` | integer | `3` | Articles an organisation or a topic needs before it gets a knowledge-base page; a `profile.watch` entry needs one. At least 1. |
| `kb_scope` | string | `"delivered"` | What the knowledge base learns from: `delivered` articles, or `kept`, every relevant article a run scored, up to `collect_max_per_run` beyond the digest, kept unsummarised and never delivered. See [Knowledge base](../guides/knowledge-base.md#learning-from-more-than-the-digest). |
| `kb_max_articles_per_build` | integer | `300` | Most articles one `kb build` sends to the model; the rest wait for the next build. At least 1. |
| `kb_ask_max_articles` | integer | `30` | Most stored articles one question sends to the model, from `kb ask` or the MCP server's `ask` tool. At least 1. Was 20 before answers covered several regions. |
| `kb_ask_plan` | boolean | `true` | One small call to the scoring model plans the search before a question is answered: search terms, regions and how recent. `false` picks by the question's words alone. |
| `delivery_schedule` | string | `"daily"` | When `run` delivers: `daily` (every run), `once-daily` (one digest a day, however often it runs), `weekly` or `monthly`. See [Delivery schedule](#delivery-schedule). |
| `delivery_weekday` | string | `"monday"` | The day of a weekly delivery, `monday` … `sunday`. |
| `delivery_day` | integer | `1` | The day of the month of a monthly delivery. Range 1–28, so every month has it. |
| `delivery_hour` | integer | `0` | The hour of a once-daily delivery, in UTC. Range 0–23. |
| `collect_max_per_run` | integer | `30` | With any schedule but `daily`, the most relevant articles one run keeps; with `kb_scope: "kept"` on a daily schedule, the most it keeps beyond the digest. At least 1. |
| `youtube_video_analysis` | boolean | `false` | Watch relevant YouTube videos with a Gemini model. See [Substack, YouTube and blogs](../guides/sources.md#youtube). |
| `youtube_video_model` | string | _(unset)_ | The Gemini model that watches videos; required when analysis is on. No default. |
| `youtube_max_videos_per_run` | integer | `3` | Most videos watched per run, highest score first. At least 1. |
| `stakes` | list or path | _(unset)_ | Up to 10 things you have at stake, or the path of a JSON file listing them. Each has a `name` and an `about`, and optionally `depends_on`, `changes_if` and an `until` date. With them, each digest opens with what affects them. They are sent to your model provider, and their names appear in your messages. See [Stakes and alerts](../guides/stakes.md). |
| `impact_max_per_run` | integer | `20` | Most articles one run judges against your stakes. At least 1. |
| `alerts` | object | _(on with `stakes`)_ | How often something that directly affects a stake may interrupt you, and where. `max_per_day` is the most impacts in any 24 hours (default `3`, `0` for none), and `delivery_platform` sends alerts somewhere other than your digest, such as Slack while the digest goes to email. What is over the limit opens your next digest. |
| `quiet_note` | boolean | `true` | With `stakes`, a digest with nothing to say is replaced by a short note of what was checked, so that silence always means Daily Scout did not run. `false` drops the note on quiet days. When Daily Scout could not check, it always says so. |
| `x` | object | _(unset)_ | The X accounts to read and the bounds on what reading them costs. See [X](../guides/sources.md#x). |
| `papers` | object | _(unset)_ | Research papers: `disciplines` to read (required with `papers` among the sources), `max_per_run` (default `200`) and an optional `contact_email` for Crossref. See [Research papers](../guides/research-papers.md). |
| `prices` | object | _(unset)_ | Your prices per million tokens, so each run states its cost. Nothing is bundled. See [Cost](#cost). |

!!! note "Validation and unknown names"
    The configuration is validated before anything runs. Wrong types, out-of-range values and
    empty strings are all reported at once, and an unknown `llm_provider`, `delivery_platform`
    or `source` is an error listing the valid names — it no longer silently falls back to the
    default. Keys starting with `_` are ignored, so comment keys are safe. An unrecognised key
    is a warning rather than an error. Run `dailyscout check` to validate without running.

## Default models

Without `model`, Daily Scout uses the newest general model in your provider's middle price
tier, as of December 2026:

| `llm_provider` | Default model |
|---|---|
| `claude` | `claude-sonnet-5-6` |
| `openai` | `gpt-6.2-sol` |
| `gemini` | `gemini-3.8-flash` |
| `litellm` | `anthropic/claude-sonnet-5-6` |

These models think before they answer, and providers bill that as output. For scoring, a
smaller model usually does and costs much less; see [Model routing](#model-routing).

Providers retire models. When the one you use goes, every request fails and the run says
that the model scored none of the new articles. Set `model` to a current one, or remove it
to use the default, and set `model_filter` and `model_summarize` the same way if you have
them.

## LLM provider examples

=== "Claude"

    ```json
    {
      "llm_provider": "claude",
      "model": "claude-sonnet-5-6"
    }
    ```

    Required env var: `ANTHROPIC_API_KEY`

    Install: included in default dependencies (`uv sync`)

=== "OpenAI"

    ```json
    {
      "llm_provider": "openai",
      "model": "gpt-6.2-sol"
    }
    ```

    Required env var: `OPENAI_API_KEY`

    Install: `uv sync --extra openai`

=== "Gemini"

    ```json
    {
      "llm_provider": "gemini",
      "model": "gemini-3.8-flash"
    }
    ```

    Required env var: `GOOGLE_API_KEY`

    Install: `uv sync --extra gemini`

=== "LiteLLM / Ollama (local, free)"

    Run any model locally via [Ollama](https://ollama.com) — no API key required.

    ```json
    {
      "llm_provider": "litellm",
      "model_filter": "ollama/llama3.2",
      "model_summarize": "ollama/mistral",
      "batch_sleep_seconds": 0.0
    }
    ```

    Install Ollama from <https://ollama.com>, then pull your models:

    ```bash
    ollama pull llama3.2
    ollama pull mistral
    ```

    Install the LiteLLM extra: `uv sync --extra litellm`

=== "LiteLLM / Groq (cloud, free tier)"

    Use Groq's free inference API for fast, zero-cost cloud LLM calls.

    ```json
    {
      "llm_provider": "litellm",
      "model_filter": "groq/llama-3.1-8b-instant",
      "model_summarize": "groq/llama-3.3-70b-versatile",
      "batch_sleep_seconds": 2.0
    }
    ```

    Get a free key at <https://console.groq.com>.

=== "LiteLLM / OpenAI"

    OpenAI's current models take Daily Scout's requests only through its Responses API, so
    put `openai/responses/` before the model's name:

    ```json
    {
      "llm_provider": "litellm",
      "model": "openai/responses/gpt-6.2-sol"
    }
    ```

    With `"llm_provider": "openai"` this is done for you.

    Required env var: `GROQ_API_KEY`

    Install: `uv sync --extra litellm`

## Delivery platform examples

=== "Slack"

    ```json
    {
      "delivery_platform": "slack"
    }
    ```

    Required env var: `SLACK_WEBHOOK_URL`

    Create an [Incoming Webhook](https://api.slack.com/messaging/webhooks) in your Slack app
    and export the URL.

=== "Microsoft Teams"

    ```json
    {
      "delivery_platform": "teams"
    }
    ```

    Required env var: `TEAMS_WEBHOOK_URL`

    Create a Workflow (Power Automate) or legacy Incoming Webhook connector in Teams and
    export the URL.

=== "Google Chat"

    ```json
    {
      "delivery_platform": "googlechat"
    }
    ```

    Required env var: `GOOGLE_CHAT_WEBHOOK_URL`

    In Google Chat, open a space → Apps & integrations → Webhooks, and copy the URL.

=== "Email (SMTP)"

    ```json
    {
      "delivery_platform": "email"
    }
    ```

    Required env vars:

    | Variable | Description |
    |---|---|
    | `EMAIL_SMTP_HOST` | SMTP server hostname |
    | `EMAIL_SMTP_PORT` | SMTP port (optional, default `587`); `465` selects implicit TLS |
    | `EMAIL_USERNAME` | SMTP login username |
    | `EMAIL_PASSWORD` | SMTP login password |
    | `EMAIL_FROM` | Sender address |
    | `EMAIL_TO` | Recipient address(es), comma-separated for multiple |

    On port `465` the connection is encrypted from the start (implicit TLS); on any other
    port it is upgraded with STARTTLS. Either way the server's certificate must be valid
    for `EMAIL_SMTP_HOST` before the password is sent. A self-signed or mismatched
    certificate is refused; if that server is one you trust, add its CA to the system trust
    store rather than disabling the check.

## Model routing

Daily Scout makes two structurally different LLM calls per run:

| Call type | Characteristics |
|---|---|
| **Filter** | Relevance classification — short input, deterministic output, cost-sensitive |
| **Summarize** | Prose generation — user-facing quality, benefits from a stronger model |

Use `model_filter` and `model_summarize` to route each task to the most appropriate model.
Both keys fall back to `model` if unset, so single-model setups continue to work unchanged.

```json
{
  "model": "claude-sonnet-5-6",
  "model_filter": "claude-haiku-5-5",
  "model_summarize": "claude-sonnet-5-6"
}
```

!!! tip "Cost savings"
    Using a fast, cheap model for filtering (e.g. Claude Haiku or `llama-3.1-8b-instant`) and
    a quality model for summaries only (e.g. Claude Sonnet or `llama-3.3-70b-versatile`) can
    reduce LLM costs by 60–70% with no perceptible quality loss on the final digest.

This behaviour is documented in [ADR-0006](../adr/0006-per-task-model-routing.md).

## Reader profile

Describe who is reading, and articles are judged against that reader's situation instead of
general interest (ADR-0013). Every field is optional. Omit `profile` entirely and articles
are scored for general interest to a professional reader, with no country, region or
industry assumed.

```json
{
  "profile": {
    "role": "Head of product at a payments start-up",
    "sector": "European fintech",
    "region": "EMEA",
    "interests": ["open banking", "embedded finance", "payments regulation"],
    "ignore": ["crypto price movements", "celebrity gossip"],
    "watch": ["European Central Bank", "Adyen"]
  }
}
```

| Field | Type | What it does |
|---|---|---|
| `role` | string | Who is reading. Summaries explain "why it matters" for this role. |
| `sector` | string | The reader's industry or market. Used in scoring, and in summaries when no `role` is given. |
| `region` | string | The reader's geographic focus, e.g. `"EMEA"`, `"APAC"`, `"Global"`. |
| `interests` | list of strings | Topics to score higher. |
| `ignore` | list of strings | Topics to treat as not relevant: such articles are categorised `Skip`. |
| `watch` | list of strings | Organisations whose appearance makes an article relevant; the model is asked to name the organisation in its reason. |

Every field you set is stated in the scoring prompt; fields you leave out are omitted, never
filled with assumed values. Each article's reason — shown by `dailyscout report` — explains
its relevance to this reader. A misspelt field is an error, so `dailyscout check` catches it,
and `check` lists the fields in effect:

```
Reader profile: interests, region, role.
```

`config.example.json` carries a profile that reproduces the persona Daily Scout used by
default before profiles existed, a newsletter editor for the Polish and European tech
ecosystem. Copy it if you relied on that behaviour.

!!! note "How well does a profile work?"
    `scripts/eval_relevance.py` measures it against your own model: it scores a fixed set of
    invented articles with and without two example profiles and reports how many of the top
    five each reader would want (ADR-0021). It calls the model, so it runs only when you run
    it.

### Deprecated: `user_context`

Configurations written before profiles used `user_context`, three free-text strings. It still
works, with a warning: `industry` becomes `sector`, `region` stays `region`, and `focus` is
split on commas into `interests`. When both are set, `profile` wins. Fields you leave out
are not filled in.

```json
{ "user_context": { "industry": "augmented reality hardware", "region": "Europe",
                    "focus": "competitor moves, supply chain shifts" } }
```

is read as

```json
{ "profile": { "sector": "augmented reality hardware", "region": "Europe",
               "interests": ["competitor moves", "supply chain shifts"] } }
```

## Environment variables

Secrets are always provided via environment variables — they must never be written into
`config.json`.

| Variable | When required |
|---|---|
| `ANTHROPIC_API_KEY` | `llm_provider=claude` (default) |
| `OPENAI_API_KEY` | `llm_provider=openai` |
| `GOOGLE_API_KEY` | `llm_provider=gemini`, or `youtube_video_analysis` on |
| `X_BEARER_TOKEN` | `x` among the sources ([how](../guides/sources.md#x)) |
| `SUBSTACK_SID` | optional: your `substack.sid` cookie, to read paid Substack posts in full ([how](../guides/sources.md#substack)) |
| `GROQ_API_KEY` | `llm_provider=litellm` with a `groq/` model |
| `SLACK_WEBHOOK_URL` | `delivery_platform=slack` (default) |
| `TEAMS_WEBHOOK_URL` | `delivery_platform=teams` |
| `GOOGLE_CHAT_WEBHOOK_URL` | `delivery_platform=googlechat` |
| `EMAIL_SMTP_HOST` | `delivery_platform=email` |
| `EMAIL_SMTP_PORT` | `delivery_platform=email` (optional, default `587`) |
| `EMAIL_USERNAME` | `delivery_platform=email` |
| `EMAIL_PASSWORD` | `delivery_platform=email` |
| `EMAIL_FROM` | `delivery_platform=email` |
| `EMAIL_TO` | `delivery_platform=email` (comma-separated for multiple recipients) |
| `DAILYSCOUT_CONFIG` | Optional — path to config file, overrides default `config.json` location |

## Delivery schedule

By default every `dailyscout run` delivers a digest. To get your news weekly or monthly
instead, set a schedule and keep running Daily Scout every day (ADR-0025):

```json
{
  "delivery_schedule": "weekly",
  "delivery_weekday": "monday",
  "top_n_stories": 25,
  "collect_max_per_run": 30
}
```

With a weekly or monthly schedule:

- **Every run collects.** It fetches, scores and summarises up to `collect_max_per_run`
  relevant articles it has not seen before, and keeps them in the store. It delivers
  nothing.
- **The first run on or after the delivery day delivers.** It sends the `top_n_stories`
  highest-scored articles collected since the last delivery, titled with the period, for
  example *Daily Scout weekly digest — 24 November – 1 December 2026*. A delivery is
  due at 00:00 UTC of `delivery_weekday` (weekly) or `delivery_day` (monthly).
- **Nothing is lost.**
  - A missed run delays the delivery to the next run; it does not skip a week.
  - A failed delivery is retried by the next run, with whatever it collected meanwhile.
  - Articles that did not fit in the digest stay in the store, and
    [`dailyscout report`](cli.md#dailyscout-report) lists them, marked *collected, not
    delivered*.
- **The very first run delivers at once,** so you can see the configuration works; the
  schedule applies from then on.
- **A period with nothing relevant** sends no message and is closed, so the next run does
  not send a one-day digest.

`dailyscout check` shows the schedule and the date of the next delivery.

### One digest a day from frequent runs

With `daily`, every run sends a digest, so running every hour would send 24. Set `once-daily`
instead and run Daily Scout as often as you like, up to once an hour:

```json
{
  "delivery_schedule": "once-daily",
  "delivery_hour": 7
}
```

Every run collects, as above, and the first one at or after `delivery_hour` (UTC) sends one
digest of everything since the last. Looking often costs little more than looking once: an
article found irrelevant is not scored again until your profile, stakes, scoring model or
`min_relevance_score` change. This is the schedule for [stakes](../guides/stakes.md):
the runs in between send you an alert when something directly affects one, and the digest
brings the rest.

!!! note "What collecting costs"
    A collecting run summarises up to `collect_max_per_run` articles where a daily run
    summarises `top_n_stories`, so with the defaults it can cost up to three times as much
    per run. Lower `collect_max_per_run`, or raise `min_relevance_score`, to spend less.
    Each run's log states what it used and, with [prices](#cost), what it cost.

!!! note "Times are UTC"
    A Monday delivery is due at 00:00 UTC, which is Sunday evening in the Americas. A run
    scheduled after that time on the delivery day delivers the same day.

The store must support collection. The built-in SQLite store does; a third-party store that
does not is refused before anything is fetched.

## Cost

Daily Scout states what each run costs, from **your** prices (ADR-0026). It ships no price
table and no run fetches one: providers change prices without notice and contracts differ,
so any bundled number would be wrong. Set your provider's current prices per million
tokens:

```json
{
  "prices": {
    "currency": "USD",
    "models": {
      "claude-sonnet-5-6": {"input": 2.00, "output": 10.00},
      "claude-haiku-5-5": {"input": 0.10, "output": 0.50}
    }
  }
}
```

The figures above are an example only. To fill in current ones, run
[`dailyscout prices suggest`](cli.md#dailyscout-prices-suggest). It looks your models up in
LiteLLM's public price list and prints this block to paste, saying where the figures came
from and when; check them against your provider's pricing page, since a community list can
be late, and it knows no negotiated price (ADR-0029). Key each model by its name exactly as
the log's `LLM usage:` lines show it. `currency` is a label (three letters, `USD` by default); nothing
is converted. A misspelt field, or a negative or missing price, is an error.

Every `run`, `kb build` and `kb ask` then logs its cost after its usage:

```
LLM usage: claude-sonnet-5-6 — 3 call(s), 12,400 input / 2,100 output tokens
LLM cost: claude-sonnet-5-6 — 0.0458 USD
Total cost: 0.0458 USD
```

A model without a price is named as `no price configured` and left out of the total, never
counted as zero. `dailyscout check` warns about each configured model that has no price.

The tokens are also kept in the store, so
[`dailyscout cost`](cli.md#dailyscout-cost) can show any past period: the total, per model,
per command, the average per day and what a 30-day month costs at that rate. Costs are
always worked out at the prices configured now, so correcting a price corrects history. The
MCP server's `ask` tool is not counted.

## Article text

When a feed carries an article's full content, as Substack and many blogs do, the article is
summarised from it with nothing more to set up. Otherwise the model summarises each article
from its source's description — an RSS item's teaser, or a Hacker News story's points and
comment count. To have those summaries written from the article's own page:

```bash
uv sync --extra fulltext      # or: pip install "dailyscout[fulltext]"
```

```json
{
  "fetch_article_text": true,
  "article_text_max_chars": 4000
}
```

- **Articles that already have text from their feed are not read again.**
- **Only the articles that make the digest are read** — at most `top_n_stories` pages, after
  scoring and before summarising. Scoring still uses the description, and `--dry-run`, which
  stops after scoring, reads nothing.
- **It is polite.** Each site's `robots.txt` is honoured for the user agent `dailyscout`; one
  request per article, one after another; every page is given up after 30 seconds. Only HTML
  pages up to 2 MB are read.
- **It never fails the run.** A page that errors, times out, is disallowed, paywalled or has
  no readable text is summarised from its description as before, and the log says why
  (`Article text unavailable for …`). A summary line counts how many articles got their text.
- **The text is kept** with the article in the store, for `retention_days`.
- Summarising prompts grow by up to `article_text_max_chars` characters per article, so the
  summarising call costs more tokens.

With `fetch_article_text` on but the extra not installed, `dailyscout check` reports it and
`dailyscout run` stops before fetching anything.

## Sources

`source` names one source, or lists several to combine in one digest. The built-in sources
are `rss`, `hackernews`, `x` (see [X](../guides/sources.md#x)) and `papers` (see
[Research papers](../guides/research-papers.md)):

```json
{
  "source": ["rss", "hackernews"]
}
```

With a list:

- **Every article competes for the same digest.** Articles from all the listed sources are
  scored together, and `top_n_stories` takes the best whichever source they came from. There
  is no per-source quota.
- **A story carried by two sources appears once** — same link, or same title ignoring case
  and surrounding spaces. The version from the source **listed first** is kept, so order the
  list by whose description you prefer the model to see.
- **One failing source does not stop the others.** It is logged
  (`Source '<name>' failed and was skipped`, or the source's own error, such as
  `Could not fetch Hacker News`) and the digest is built from the rest. Only when no source
  returns anything does the run end without a digest.
- Each name may appear once, and `dailyscout check` reports an unknown name by its position,
  e.g. `source[1]`.
- Source-specific settings (`feed_path`, `hn_min_points`, `hn_max_stories`, `x`, `papers`) apply to
  their source wherever it appears in the list. Every source's articles add to the LLM calls a run
  makes.

### Hacker News

```json
{
  "source": "hackernews",
  "hours_back": 24,
  "hn_min_points": 150,
  "hn_max_stories": 20
}
```

Fetches stories posted within `hours_back` that reached `hn_min_points`, most popular first,
at most `hn_max_stories` of them, with one request to the
[Algolia HN Search API](https://hn.algolia.com/api). No API key is needed.

- Each article links to the story's page; an *Ask HN* or other text post links to its Hacker
  News discussion.
- The model judges a story on its title, its points and comment count, and a text post's own
  text. It does not read the linked page.
- If Hacker News cannot be reached, the run logs `Could not fetch Hacker News` and ends without
  a digest, as when no feed returns anything.

Raise `hn_min_points` for a shorter, more selective digest. `top_n_stories` and
`min_relevance_score` still apply after scoring.

### RSS feeds

RSS feeds are loaded from a feed file bundled with the package, or from your own file via
`feed_path`. The file maps region names to lists of feed objects:

```json
{
  "EMEA": [
    {
      "name": "TechEU",
      "url": "https://tech.eu/feed",
      "description": "European tech startup news"
    }
  ],
  "US/NORAM": [
    {
      "name": "TechCrunch",
      "url": "https://techcrunch.com/feed/",
      "description": "Tech startup news and analysis"
    }
  ]
}
```

The bundled feed file includes feeds across three regions: **APAC**, **EMEA**, and
**US/NORAM**. To add, remove or replace feeds, write your own file in the same shape and set
`feed_path` to it — the bundled file lives inside the installed package and should not be
edited.

!!! note "Region keys are arbitrary"
    Region names (e.g. `"EMEA"`, `"US/NORAM"`) are treated as labels only — they do not affect
    filtering or scoring unless referenced in `profile.region`.

# Technical Specification: Daily Scout

**Version:** 1.146 | **Status:** Draft | **Last Updated:** 2026-12-30
**PRD Reference:** [docs/product/prd.md](../product/prd.md) *(authored after this baseline —
see the brownfield note below)*
**Spec Owner:** Vedoma

> **Brownfield baseline.** Daily Scout shipped v0.4.0 before Spec-Driven Development was
> adopted. This document began as **archaeology, not design**: a record of what the code at
> v0.4.0 actually did. It is kept true as deltas under [`docs/changes/`](../changes/) fold in
> and fixes land, so that future work always arrives against a spec that is true.
>
> **Documented deviation from `prompts/spec.md`:** that prompt requires an accepted
> `docs/product/prd.md` as input. No PRD authored this system — it predates the process — so
> the precondition cannot be met and the spec derives from the source tree instead. The PRD
> follows separately and describes *direction*, which the change deltas serve. Recorded here
> rather than silently ignored, per constitution C2.
>
> Where behaviour is surprising, this document describes **what the code does**, not what
> the documentation claims. Divergences are catalogued in §9.

---

## 1. System Overview

<!-- AMENDED: AMEND-2026-11-28-06, AMEND-2026-12-04-19 -->
Daily Scout is a **single-shot batch CLI**. One invocation fetches articles from the
configured sources — RSS feeds (newsletters, YouTube channels and blogs among them), Hacker
News, X accounts, or several of them — asks an LLM
to filter and score them, asks the LLM to summarise the survivors, renders a digest, and
<!-- AMENDED: AMEND-2026-11-27-08 -->
posts it to one chat or email destination. The process then exits. Nothing runs between
invocations and nothing listens on the network; **the only state between runs is the
article store** (§4.3), which remembers what has been delivered.

<!-- AMENDED: AMEND-2026-12-03-08 -->
With a weekly or monthly `delivery_schedule` (§2.6, ADR-0025), <!-- AMENDED: AMEND-2026-12-30-02 --> or `once-daily`
(ADR-0035), an invocation still fetches, scores and summarises, but keeps the result in the
store as **collected**, and posts only when a delivery is due: then one digest of the
period's best collected articles. The reader's scheduler still starts every run; Daily Scout
keeps no clock of its own.

<!-- AMENDED: AMEND-2026-12-30-02 -->
When the reader declares **stakes** (§2.2, §2.6, ADR-0034), a run also judges what the news
means for them. A confirmed direct impact is sent at once as an alert, to the digest's
destination or one of its own (ADR-0035); the rest opens the digest, which ends with what was
checked, and an empty digest is replaced by a note that says so (ADR-0036). `dailyscout impact`
lists what was found, with no model.

<!-- AMENDED: AMEND-2026-11-30-06 -->
A separate invocation, `dailyscout kb build` (§2.8), turns that history into a knowledge base
of Markdown pages. It is scheduled by the reader, never by `run`; its pages are derived from
the store and can be deleted and rebuilt from it. <!-- AMENDED: AMEND-2026-12-18-01 --> With
`kb_scope: "kept"` it also learns from the relevant articles a run kept but did not deliver
(ADR-0031).

<!-- AMENDED: AMEND-2026-12-01-08 -->
`dailyscout kb ask` answers a question from the knowledge base in one invocation
<!-- AMENDED: AMEND-2026-12-18-01 --> (planning the search first, ADR-0032), and `dailyscout kb trends`
counts what is rising, with no model.
`dailyscout kb serve` is the only process that keeps running: an MCP server that a client
starts and talks to over stdio, which reads the store on each request, writes nothing, and
exits when the client disconnects.

### 1.1 Architecture Diagram

<!-- AMENDED: AMEND-2026-11-28-11, AMEND-2026-12-04-14, AMEND-2026-12-12-06 -->
```mermaid
flowchart TD
    CLI["dailyscout run<br/>(cli.py)"] --> MAIN["pipeline.main()"]
    MAIN --> CFG["load_config()<br/>defaults + JSON, shallow merge"]
    MAIN --> BUILD["create_source() / create_llm()<br/>create_delivery() / create_store()<br/>registry lookup"]
    BUILD --> FETCH["SourceAdapter.fetch()<br/>RSS feeds, Hacker News, X, research papers;<br/>several merged, dedup, hours_back"]
    FETCH --> SEEN["ArticleStore.has_delivered()<br/>drop already-delivered links"]
    SEEN --> FILTER["LLMAdapter.filter_and_categorize()<br/>batched, retried, scored 0-10"]
    FILTER -->|"--dry-run"| PRINT["print to stdout, exit 0"]
    FILTER -->|"with stakes"| JUDGE["ImpactWatch.judge()<br/>marked articles, quote checked by code"]
    JUDGE --> ALERT["Alerts.send()<br/>confirmed direct impacts,<br/>within the limit"]
    JUDGE --> SUBST
    FILTER --> SUBST["add_substack_text()<br/>only with SUBSTACK_SID;<br/>*.substack.com posts in full"]
    SUBST --> VIDEO["watch_videos()<br/>only with youtube_video_analysis;<br/>best-scored videos, bounded"]
    VIDEO --> TEXT["add_article_text()<br/>only if fetch_article_text;<br/>survivors without text, robots.txt honoured"]
    TEXT --> SUM["LLMAdapter.generate_summaries()<br/>single un-batched call"]
    SUM --> FMT["DeliveryAdapter.format_message()<br/>format_briefing() with stakes"]
    FMT --> SEND["DeliveryAdapter.deliver()<br/>HTTP 200 or SMTP"]
    SEND --> REC["ArticleStore.record_delivery()<br/>then prune()"]
    REC --> EXIT["exit 0 / 1"]
```

Adapters are constructed **before** any network work, so a missing credential fails fast
rather than after a full fetch.

<!-- AMENDED: AMEND-2026-12-01-06 -->
### 1.2 Technology Stack

| Layer | Choice | Notes |
|---|---|---|
| Language | Python `>=3.11` | CI matrix 3.11, 3.12, 3.13, 3.14 and 3.15 <!-- AMENDED: AMEND-2026-12-10-06 --> |
| CLI | Click `>=8.1` | `[project.scripts] dailyscout = "dailyscout.cli:cli"` |
| Feed parsing | feedparser `>=6.0` | Parses bytes; it does not fetch |
| HTTP | requests `>=2.33` | Webhook delivery, `timeout=30`; feed download, the Hacker News API, the X API, the papers catalogs (arXiv, HAL, Crossref) and the community price list, `timeout=10` <!-- AMENDED: AMEND-2026-12-12-06 --> |
| Default LLM | anthropic `>=0.40` | **Core dependency, not optional** |
| Optional LLMs | `openai` (`>=1.66`), `gemini` (`google-genai`), `litellm` (`>=1.95`) extras | Lazily imported, guarded `ImportError` |
| Article text | `fulltext` extra (`trafilatura`) | Needed only with `fetch_article_text`; checked before any work (ADR-0017) |
| MCP server | `mcp` extra (`mcp>=2.3,<3`, the official SDK) | Needed only by `dailyscout kb serve`, the only module that imports it (ADR-0024) |
| Email | stdlib `smtplib` / `email.mime` | STARTTLS, or implicit TLS on port 465; `timeout=30` |
| Build | hatchling | Wheel packages `src/dailyscout` only |
| Quality | ruff, mypy (non-strict), bandit, pytest + syrupy + Hypothesis | Coverage gate 80%, CI-only; untrusted text, links and model answers are tested with random input, the same in every run <!-- AMENDED: AMEND-2026-12-30-08 --> |

## 2. Component Specifications

### 2.1 CLI (`cli.py`)

<!-- AMENDED: AMEND-2026-11-27-08 -->
<!-- AMENDED: AMEND-2026-11-30-05, AMEND-2026-12-04-04, AMEND-2026-12-04-13 -->
<!-- AMENDED: AMEND-2026-12-09-03 -->
Group `dailyscout` with ten commands, one of them an alias and two of them groups of
subcommands. Commands exit `0` on success and
`1` on failure; Click itself exits `2` on a usage error (an unknown command or option).

- **`run`** — options `--config PATH` (default `None`), `--dry-run` (flag), `--verbose`
  (flag). Config resolution order, shared by `check` and `report`: `--config`, then
  `$DAILYSCOUT_CONFIG`, then `config.json` in the working directory, then the built-in
  defaults. Only the implicit `config.json` may be absent: **a named file that does not
  exist fails with exit `1`**, naming the path.
  Delegates to `pipeline.main()` and raises `SystemExit` with its return value.
- **`init`** — no options. Writes `config.json` into **`os.getcwd()`** using the
  `_DEFAULT_CONFIG` keys. If the file exists it prints a skip message and exits 0.
- **`check`** — options `--config PATH`. Validates a configuration without running the
  pipeline, reporting every problem in one run: schema problems, and the `source`,
  `llm_provider`, `delivery_platform` and `store` names against their registries, skipping a
  key the schema already flagged. Every name in a `source` list is resolved, and an unknown
  one is named by its index (`source[1]`). With `fetch_article_text` on, a missing `fulltext`
  extra is a problem naming it. Lists the environment variables the LLM and delivery
  adapters require, each marked set or not set; never prints a credential value. Makes no
  network call. <!-- AMENDED: AMEND-2026-12-03-06 --> With any
  `delivery_schedule` but `daily`, it also shows the schedule and the next delivery: a date
  (with its hour for `once-daily`), or "the next
  run" when one is due or nothing has been delivered (`@AC-schedule-9`). The last delivery
  is read from the SQLite store's file opened read-only; a missing file is read as no
  delivery, and nothing is created or migrated. <!-- AMENDED: AMEND-2026-12-04-01 --> It
  says how many models `prices` prices and warns, with `!`, about each configured model
  (`model_filter` and `model_summarize`, each falling back to `model`) that has none; with
  no `prices`, it says runs report tokens, not cost.
- **`validate`** — an alias for `check`, under the name a user is as likely to guess.
- **`report`** — options `--config PATH`, `--since PERIOD` (default `30d`), `--with-text`
  (flag; AMEND-2026-12-04-08). Prints a Markdown
  period report from stored history to stdout. See §2.7.
<!-- AMENDED: AMEND-2026-12-29-08 -->
- **`impact`** — options `--stake NAME`, `--since PERIOD` (default `90d`, `report`'s syntax),
  `--near-misses` (flag), `--format text|markdown` and `--config PATH`. Prints what has
  affected the reader's stakes (ADR-0036, `impact_report.py`, `@AC-coverage-7`), from the store
  alone: it needs no model key, contacts nothing and writes nothing. Impacts are grouped by
  stake, those set first and in their order, then those once recorded, newest first in each:
  the day, the level in words, the effect, the quote or that none was found, and every article
  with its link. Later reports of an event are listed under it; one whose event is older than
  the window stands on its own. `--near-misses` prints instead the articles set aside, each
  with its stakes and the reason (`@AC-coverage-4`). Both end with the coverage statement for
  the window (§2.6). A stake is named ignoring case, and may have ended or been removed; one
  neither set nor recorded is an error naming those that are, exit 1. An empty window exits 0.
  Nothing of a stake but its name is shown. Every text is escaped for the format, and only
  `http(s)` links are printed (ADR-0019).
<!-- AMENDED: AMEND-2026-12-04-04 -->
- **`cost`** — options `--config PATH`, `--since PERIOD` (default `30d`, `report`'s syntax).
  Prints, as plain text, what the usage ledger holds for the window, costed at the prices
  configured now (ADR-0026, `@AC-cost-4`, `@AC-cost-5`): the total, saying which unpriced
  models it leaves out; per model, the calls, input and output tokens and cost or `no
  price`; <!-- AMENDED: AMEND-2026-12-04-16 --> per paid source and unit (`By source:`); per
  command (`run`, `kb build`, `kb ask`); and, when anything is priced, the
  average per day over the days since the window's first entry and a 30-day month at that
  average. Without `prices` it shows tokens only. A window past `retention_days` is clamped
  and says so. An empty window exits `0`; an invalid period or configuration, or a store
  that cannot be opened or keeps no usage, exits `1` with one line.
<!-- AMENDED: AMEND-2026-12-01-05, AMEND-2026-12-01-07 -->
<!-- AMENDED: AMEND-2026-12-04-13 -->
- **`discover`** `URL` — no options. Finds the feeds a page announces (ADR-0027, `discover.py`)
  and prints them as a JSON list of feed-file entries (`name`, `url`, `description`), in
  page order (`@AC-pub-8`). An `http(s)` address only. A YouTube `/channel/UC…` address maps
  to the channel's feed with no request. Otherwise the page is read once, with the feeds'
  bounds (10 s per operation, 30 s in all, 2 MB): a response that parses as a feed is
  reported as itself; an HTML page yields every distinct `http(s)` `href` of its
  `<link rel="alternate">` tags of type `application/rss+xml` or `application/atom+xml`,
  resolved against the page, named by the tag's `title` or else the page's. No feed, or a
  page that cannot be read, is a one-line error and exit 1; on YouTube (`youtube.com` or a
  subdomain of it, matched exactly <!-- AMENDED: AMEND-2026-12-10-01 -->) the message suggests
  the `/channel/` address, since a consent page may stand in for the channel
  (`@AC-pub-9`). Writes nothing. <!-- AMENDED: AMEND-2026-12-04-18 --> An X profile address
  (`x.com` or `twitter.com`, `/<handle>`) is looked up instead (ADR-0028): one
  `GET https://api.x.com/2/users/by/username/<handle>` with `X_BEARER_TOKEN`, printing the
  `{"username", "id"}` entry for `x.accounts` and, on stderr, that it was one paid user read
  (`@AC-x-8`). No token, an unknown account or a refused request is a one-line error and
  exit 1; without the token nothing is sent.
<!-- AMENDED: AMEND-2026-12-09-03 -->
- **`prices`** — a group with one subcommand. **`prices suggest`** takes `--config PATH`,
  resolved as for `run`, and suggests prices for the configured models from LiteLLM's
  community price list (ADR-0029, `price_list.py`, read and matched as §6 states). It
  prints, as plain text: the list's address and the time it was read, with a request to
  check the figures against the provider's pricing page; a `"prices"` block in `USD` with
  one entry per suggested model, valid to paste into the configuration; and a `!` line per
  model the list does not know, per configured price that differs from the list's, per
  long-context tier, and, with another `currency`, that nothing was converted
  (`@AC-prices-1` … `@AC-prices-3`). With `prices` already configured it says to merge.
  It never writes the configuration. An invalid configuration is refused before any
  request; a list that cannot be read or parsed exits `1` with one line and no block
  (`@AC-prices-4`). No other command reads the list (`@AC-prices-5`).
- **`kb`** — a group of subcommands, each taking `--config PATH` and `--verbose`, resolved
  as for `run`. **`kb build`** builds or updates the knowledge base; `run` never calls it.
  **`kb ask QUESTION`** answers a question from it. <!-- AMENDED: AMEND-2026-12-18-01 --> **`kb trends`**
  counts what is rising in it. **`kb serve`** offers it to MCP clients over stdio. See §2.8.

<!-- AMENDED: AMEND-2026-12-27-01 -->
`--verbose` lowers the root log level to `DEBUG`. **There are no `logger.debug()` calls in
`src/`**, so it changes nothing this application emits; only third-party DEBUG output
appears. That output can hold the whole requests sent to the model provider, the reader
profile included. A `run` logs only errors from `urllib3`, with or without `--verbose` (§5).
<!-- AMENDED: AMEND-2026-12-25-05 -->
With stakes watched, a `run` keeps the rest of that output off too, since it holds whole
prompts (§2.6).

### 2.2 Configuration (`config.py`)

<!-- AMENDED: AMEND-2026-11-27-08 -->
`load_config(path)` returns `{**_DEFAULT_CONFIG, **user_config}` with `_`-prefixed keys
removed, then validates it — a **shallow, one-level merge**. The nested objects (`profile`,
`user_context`) have no defaults and are taken as supplied; there is no deep merge. With no
file present, a copy of the defaults is returned.

<!-- AMENDED: AMEND-2026-12-29-01 -->
**`model` defaults to the provider's own.** When the file sets no `model`, it becomes the
default of the configured `llm_provider` from `default_models.py`: `claude-sonnet-5-6`,
`gpt-6.2-sol`, `gemini-3.8-flash`, or `anthropic/claude-sonnet-5-6` for `litellm`. Any other
provider gets Claude's, as before. (Until 0.8.3 every provider got Claude's, so naming only
`openai` or `gemini` sent that provider a model it does not have.) Each default is the
provider's newest general model in its middle price tier when the release was made. Moving to
a current model once the old one is retired is a fix, not a breaking change (ADR-0018): no
working configuration depends on the old one.

<!-- AMENDED: AMEND-2026-11-28-02, AMEND-2026-11-30-01, AMEND-2026-12-01-01, AMEND-2026-12-03-01 -->
`_DEFAULT_CONFIG` (the complete set):

| Key | Default |
|---|---|
| `top_n_stories` | `10` |
| `hours_back` | `24` |
| `min_relevance_score` | `5` |
| `batch_size` | `5` |
| `entries_per_feed` | `20` |
| `source` | `"rss"` |
| `llm_provider` | `"claude"` |
| `model` | `"claude-sonnet-5-6"` |
| `retry_max_attempts` | `3` |
| `store` | `"sqlite"` |
| `retention_days` | `365` |
| `hn_min_points` | `100` |
| `hn_max_stories` | `30` |
| `fetch_article_text` | `false` |
| `article_text_max_chars` | `4000` |
| `kb_min_mentions` | `3` |
| `kb_max_articles_per_build` | `300` |
| `kb_scope` | `"delivered"` |
| `kb_ask_max_articles` | `30` |
| `kb_ask_plan` | `true` |
| `delivery_schedule` | `"daily"` |
| `delivery_weekday` | `"monday"` |
| `delivery_day` | `1` |
| `delivery_hour` | `0` |
| `collect_max_per_run` | `30` |
| `quiet_note` | `true` |
| `youtube_video_analysis` | `false` |
| `youtube_max_videos_per_run` | `3` |
| `impact_max_per_run` | `20` |

<!-- AMENDED: AMEND-2026-11-28-05 -->
`source` is a non-empty string, or a non-empty list of distinct non-empty strings (ADR-0015).
An empty list, a non-string or empty entry and a repeated name are each reported naming the
entry, such as `source[1]`.

`hn_min_points` (≥ 0) and `hn_max_stories` (1–1000) select Hacker News stories (ADR-0014) and
are validated whichever source is selected, but read only by the Hacker News adapter.

<!-- AMENDED: AMEND-2026-11-28-09 -->
`fetch_article_text` (boolean) turns on article text for summaries (ADR-0017), and
`article_text_max_chars` (500–20000) bounds the text given to the model per article. With
`fetch_article_text` on and the `fulltext` extra not installed, `run` logs a problem naming
the extra and exits 1 before any source is built.

<!-- AMENDED: AMEND-2026-11-30-01 -->
`kb_min_mentions` and `kb_max_articles_per_build` (integers ≥ 1) and `kb_path` (a non-empty
string) configure the knowledge base (ADR-0023). They are validated by `check` like any other
key, but read only by `dailyscout kb build`. <!-- AMENDED: AMEND-2026-12-17-03 --> `kb_scope`,
`"delivered"` (the default) or `"kept"`, says what the knowledge base learns from
(ADR-0031); `run` and `kb build` read it (§2.6, §2.8). An unset `kb_path` resolves, through
`kb.resolve_kb_path`, to a `knowledge-base` directory beside the store file; resolving it
creates nothing.

<!-- AMENDED: AMEND-2026-12-01-01 -->
`kb_ask_max_articles` (an integer ≥ 1) is the most articles one question to the knowledge
base sends to the model (ADR-0024). It is validated by `check`, but read only when the
knowledge base is asked. <!-- AMENDED: AMEND-2026-12-17-06 --> `kb_ask_plan` (a boolean, default `true`)
says whether one small call plans the search first (ADR-0032).

<!-- AMENDED: AMEND-2026-12-03-01 -->
`delivery_schedule` (`"daily"`, `"weekly"` or `"monthly"`, <!-- AMENDED: AMEND-2026-12-29-04 --> or
`"once-daily"`, ADR-0035), `delivery_weekday` (a lowercase weekday name), `delivery_day`
(1–28), `delivery_hour` (0–23, UTC, for `once-daily`) and `collect_max_per_run` (an integer
≥ 1) configure scheduled delivery (ADR-0025). They are validated by `check` and read by `run` (§2.6).

<!-- AMENDED: AMEND-2026-12-04-01 -->
<!-- AMENDED: AMEND-2026-12-04-10 -->
`youtube_video_analysis` (boolean), `youtube_video_model` (a non-empty string, with **no
default**: model names change faster than releases) and `youtube_max_videos_per_run` (an
integer ≥ 1) configure watching YouTube videos (ADR-0027). With analysis on and no model,
`check` reports a problem. With analysis on, `check` lists `GOOGLE_API_KEY` under
`video:gemini` whatever `llm_provider` is, and both `check` and `run` report a missing
`gemini` extra before anything is fetched. `run` reads them (§2.4, AMEND-2026-12-04-12).

<!-- AMENDED: AMEND-2026-12-04-15 -->
`x` (absent by default; ADR-0028) configures the X source: `accounts`, a list of
`{username, id}` with the id as a string of digits; `include_replies` and `include_reposts`
(booleans); `max_posts_per_run` (an integer ≥ 1); and `monthly_budget` (a number ≥ 0, in
`prices.currency`). It is validated field by field like `profile`, and an unknown field is
an error. A `monthly_budget` without `prices.sources.x.post_read` is a problem, since the
budget cannot be measured (`@AC-x-6`). With `x` among the sources, `check` lists
`X_BEARER_TOKEN` under `source:x`.

<!-- AMENDED: AMEND-2026-12-12-03 -->
`papers` (absent by default; ADR-0030) configures research papers: `disciplines`, a list of
ids from the shipped catalog (§2.3); `max_per_run` (an integer ≥ 1); and `contact_email` (a
string with an `@`). It is validated field by field like `x`, and an unknown field is an
error. An id the catalog does not ship is a problem naming it and listing the valid ids
(`@AC-paper-2`). With `papers` among the sources, a missing or empty `disciplines` is a
problem saying one is needed (`@AC-paper-3`). Nothing in `papers` is a secret: `check`
lists no environment variable for it.

`prices` (absent by default; ADR-0026) is the reader's price table: `currency`, a
three-letter label defaulting to `USD` that is never converted, and `models`, mapping each
model name to non-negative `input` and `output` prices per million tokens, and `sources`
(ADR-0028), mapping a source name to non-negative prices per unit, such as
`{"x": {"post_read": 0.005}}`. It is validated
field by field like `profile`: an unknown field, a missing or negative price, or a
non-number is an error naming it. **No price is bundled, and no run fetches one** <!-- AMENDED: AMEND-2026-12-09-04 -->
(`prices suggest` only prints suggestions for the reader to paste, §2.1). `cost.py` reads it, for
`check`, for the cost lines of `run`, `kb build` and `kb ask` (§6), and for `dailyscout cost`.

Keys that are **read by code but absent from the defaults**, each with a literal fallback at
its read site: `delivery_platform` (`"slack"`), `batch_sleep_seconds` (`1.0`),
`model_filter` / `model_summarize` (fall back to `model`), `feed_path` (the bundled feed
file), `feed_collections` (none; ADR-0033), `stakes` (none; ADR-0034), `store_path` (`$XDG_DATA_HOME/dailyscout/articles.db`, else
`~/.local/share/dailyscout/articles.db`), `profile` (absent), the deprecated
`user_context` (absent), and `kb_path` (beside the store file).

**`profile`** (ADR-0013) is validated field by field: `role`, `sector` and `region` must be
strings, and `interests`, `ignore` and `watch` lists of non-empty strings. Unlike unknown
top-level keys, which warn, **an unknown field inside `profile` is an error** naming it — a
misspelt field would otherwise silently leave the reader on general-interest scoring.

<!-- AMENDED: AMEND-2026-12-25-02 -->
**`stakes`** (ADR-0034) is what the reader has at stake: a list of at most 10, or the path of
a JSON file holding that list, relative to the working directory like `feed_path`. Each has
a `name` (at most 60 characters, unique ignoring case and spacing) and an `about` (at most
300), and may have `depends_on` and `changes_if` (lists of at most 10 strings of at most 80
characters) and `until` (a `YYYY-MM-DD` date). An unknown field is an error, as in `profile`.
Every problem names the stake and the field and never repeats what a field holds, since
that describes private plans (`@AC-impact-7`). A file is read when the configuration loads,
and its list takes the path's place, so a missing or malformed file is reported like any
other problem.

`stakes.resolve_stakes` returns the stakes watched on a given UTC date. A stake is watched up
to and including its `until`; after that a run logs a warning that it has ended, naming it
and nothing else of it (`@AC-impact-8`). `check` lists the watched stakes by name, with their
last day, and the ended ones. `impact_max_per_run` bounds how many marked articles one run
judges.

<!-- AMENDED: AMEND-2026-12-29-03 -->
**`alerts`** (ADR-0035) says how often an impact may interrupt the reader and where:
`max_per_day` (0 to 20 impacts in any 24 hours, default 3; 0 sends none) and
`delivery_platform` (a registered delivery adapter, default the digest's). An unknown field is
an error. With stakes set alerts are on, and without them the setting is inert. `check`
states the limit and the platform, and lists that platform's credentials when it is not the
digest's. <!-- AMENDED: AMEND-2026-12-29-07 --> `quiet_note` (a boolean, default `true`; ADR-0036) says whether an empty digest is
replaced by a note of what was checked. Without stakes it is inert.

Configuration is **validated against a declared schema** (`config_schema.py`) before any
adapter is built or network call made. Wrong types, out-of-range values, empty strings and
values outside a key's fixed set of names are reported — all of them, not just the first — and `_`-prefixed documentation keys are stripped
rather than reaching the runtime config. An unknown key warns rather than failing, so a
config written for a newer version still loads. `dailyscout check` runs this validation
without executing the pipeline.

<!-- AMENDED: AMEND-2026-11-27-11 -->
A configured `feed_path` must also name a readable JSON file. This is checked when the
configuration loads and reported with any schema problems, so `check` catches it and `run`
fails before any adapter is built.

The default config path is `config.json` in the **current working directory** — where
`dailyscout init` writes it. (It was previously derived from `__file__`, which resolved inside
the Python installation once the package was installed, so a config written by `init` was
never read by any other command.)

The schema and its validation strategy were settled by CHANGE-0001 (#66, #67), which
resolved the defects in §9 that the absence of a schema had caused.

### 2.3 Source adapters (`sources/`)

<!-- AMENDED: AMEND-2026-11-28-06, AMEND-2026-12-04-17, AMEND-2026-12-12-04 -->
Four source implementations ship: `RSSSource`, registered as `rss`, `HackerNewsSource`,
registered as `hackernews` (ADR-0014), `XSource`, registered as `x` (ADR-0028), and
`PapersSource`, registered as `papers` (ADR-0030). The `source` configuration key (default `rss`) names
one source or lists several, and `create_source(config)` constructs them. Adding a source
means installing a package that registers one, not editing `pipeline.py`.

#### Several sources (`sources/combined.py`)

For a list, `create_source` resolves and constructs every named source, in list order,
before anything is fetched, and returns a `CombinedSource` (ADR-0015), which is not itself
registered. Its `fetch` calls each source with the same configuration and keeps the first
occurrence of each story: a later article is dropped when its non-empty `link`, or its
title lower-cased and stripped, was already seen. The first-listed source's version of a
story therefore wins. A source that raises is logged at ERROR — `Source '<name>' failed and
was skipped` — and contributes nothing; the others still run. A source that fails by
returning nothing, as both built-ins do, simply contributes nothing. When no source
contributes, the run ends as for an empty fetch (exit 1; <!-- AMENDED: AMEND-2026-12-30-02 --> with stakes, §2.6). The merged articles are scored as
one pool, so `top_n_stories` and `min_relevance_score` apply across sources; there is no
per-source quota.

#### RSS (`sources/rss.py`)

The feed file path is settable from configuration via `feed_path`;
an explicit constructor argument still wins, then the config key, then the feed file bundled
with the package.

<!-- AMENDED: AMEND-2026-11-28-08 -->
`feeds/default.json` maps region → feed descriptors: `APAC` (6), `EMEA` (8), `US/NORAM` (10)
= 24 feeds. Each descriptor's `description` field is read by nothing.

<!-- AMENDED: AMEND-2026-12-17-10 -->
**Feed collections** (ADR-0033). `feed_collections` names bundled collections: `default`
(the file above) and each `feeds/collections/<name>.json` in the package, in the same
format, read through package resources. With `feed_collections`, the named collections are
read, merged by region in the order given, and then the reader's `feed_path` file when it is
set; a URL listed more than once is read once, under its first region (`@AC-feeds-1`,
`@AC-feeds-3`). Without it, the source reads `feed_path` or the bundled default exactly as
before (`@AC-feeds-2`). `check` refuses an empty list, an unknown or repeated name, naming
the collections that exist (`@AC-feeds-4`). `config.feed_collection_names()` lists them,
`default` first. Every shipped collection is tested to have regions and, per feed, a name,
a description and an `https` address (`@AC-feeds-5`).

<!-- AMENDED: AMEND-2026-12-17-11 -->
Three collections ship (ADR-0033), each feed fetched with feedparser's own User-Agent on
2026-12-17 and found alive with links: `health-ai` (16 feeds: `EMEA` 4, `US/NORAM` 5, `APAC`
4, `Global` 3), `health-regulation` (15: `EMEA` 6, `US/NORAM` 5, `APAC` 3, `Global` 1) and
`veterinary` (15: `EMEA` 5, `US/NORAM` 4, `APAC` 3, `Global` 3). A feed that refused
automated readers was left out, never worked around.

Per entry, in order:

1. **Date filter** — <!-- AMENDED: AMEND-2026-12-17-09 --> the entry's date is `published_parsed`, or,
   when it has none, `updated_parsed`: Atom feeds such as GOV.UK's and canada.ca's date
   items only with `<updated>`, and RSS 1.0 feeds only with `dc:date`, which feedparser
   reports as the update time. The entry is dropped when that date is older than
   `now(UTC) - hours_back`. **Entries with neither are always kept**, so the window is not
   enforced for them. feedparser normalises both to UTC, and the code treats them as UTC.
   `published` takes the raw `published` string, else the raw `updated`, else `"Unknown"`.
2. **URL dedup** — skip if `entry.link` was already seen. The default for a missing link is
   `""`, so the first link-less entry is kept and every later one is discarded as a duplicate.
3. **Title dedup** — case-insensitive, whitespace-trimmed exact match. No punctuation
   normalisation, no fuzzy matching.
4. Construct `NewsArticle` with `description = strip_html(raw)[:500]`. <!-- AMENDED: AMEND-2026-12-30-07 -->
   Markup Python's parser does not know, such as `<![x[`, is skipped up to its `>`
   (`helpers.TolerantHTMLParser`): older patch releases of Python raise for it (#653).
   <!-- AMENDED: AMEND-2026-12-04-06 --> When the entry carries its own content
   (`content:encoded` in RSS, `content` in Atom, both read as feedparser's
   `entry.content`), `text` is that content converted by `helpers.html_to_text` — block
   elements end a line, whitespace collapses, script and style content is dropped — and
   capped at `article_text_max_chars`; otherwise `text` is unset (ADR-0027, `@AC-pub-1`). A
   Substack post, or a blog that publishes its posts in full, is therefore summarised from its
   own text with no page fetched.

Within a run, articles are deduplicated by URL and normalised title. **Across runs**, an
article already delivered is excluded using the article store (§4.3), so overlapping
windows no longer re-deliver the same story. A failing feed is caught per-feed and logged at
WARNING, so one bad feed cannot abort a run — but an error mid-loop abandons that feed's
remaining entries.

<!-- AMENDED: AMEND-2026-11-27-05 -->
Each feed is downloaded with `requests` rather than by feedparser, which accepts no timeout.
Every socket operation has a 10-second timeout, and the download runs on a daemon thread
that is abandoned after **30 seconds** in total — the bound that also covers name resolution
and a server sending a byte at a time. A timed-out feed, or one answering with an HTTP error
status, fails like any other feed. The body is parsed with its `Content-Type` and final URL,
so encoding detection and relative-link resolution are unaffected.

#### Hacker News (`sources/hackernews.py`)

One request per run to the Algolia HN Search API (`hn.algolia.com/api/v1/search`) asks for
stories created within `hours_back` with at least `hn_min_points` points, and at most
`hn_max_stories` of them. The results are ordered by points, highest first, deduplicated by
link and capped at `hn_max_stories`. Each story becomes an article:

| Field | Value |
|---|---|
| `link` | The story's URL; for a text post without one, `https://news.ycombinator.com/item?id={id}` |
| `description` | `"{points} points and {comments} comments on Hacker News."`, then a text post's own text with HTML stripped; capped at 500 characters |
| `published` | The story's creation time, ISO 8601 |
| `source` / `region` | `"Hacker News"` / `"Global"` |

The request is bounded like a feed download: every socket operation times out after 10
seconds and the request is abandoned after 30. A network error, timeout, HTTP error status
or a response without a list of hits is logged at ERROR naming Hacker News, and the adapter
returns no articles, so the run ends as for an empty fetch (exit 1; <!-- AMENDED: AMEND-2026-12-30-02 --> with stakes, §2.6). The model therefore
judges a story on its title, points and comment count, never the linked page (§2.4).

<!-- AMENDED: AMEND-2026-12-04-17 -->
#### X (`sources/x.py`)

X's official API v2, pay-per-use, with the reader's app-only `X_BEARER_TOKEN`; `from_env`
fails naming it when unset, before anything is fetched (`@AC-x-7`). For each account in
`x.accounts`, in order, `GET https://api.x.com/2/users/<id>/tweets` asks for posts since
`hours_back` (`start_time`), with `tweet.fields=created_at,note_tweet` and, unless
`include_replies` / `include_reposts`, `exclude=replies,retweets` (`@AC-x-2`). Pages are
followed by `next_token`. Accounts are configured by id, so no handle is ever looked up
during a run. Each post becomes an article (`@AC-x-1`):

| Field | Value |
|---|---|
| `title` | The text's first non-empty line, cut at a word to 120 characters with `…` |
| `link` | `https://x.com/<username>/status/<id>` |
| `description` | The text on one line, capped at 500 characters |
| `text` | The full text — `note_tweet.text` for a long post, else `text` — capped at `article_text_max_chars` |
| `published` / `source` / `region` | `created_at` / `X · @<username>` / `X` |

**Reads are bounded** (`@AC-x-4`, `@AC-x-5`). The allowance is `x.max_posts_per_run`
(default 100), lowered to what the remaining budget pays for at
`prices.sources.x.post_read` when the pipeline passes one (§2.6), and the lowering is logged.
Each request asks for at most the allowance left, and none is made with fewer than 5 left,
X's smallest page, so the allowance is never exceeded; the accounts not reached are logged.
`usage()` reports `post_read`, one per post returned. Every request is bounded like a feed
(10 s per operation, 30 s in all). A failed request, a status other than 200, or an answer
that is not JSON ends X's part of the run with one ERROR line naming X; what was read stays,
and the other sources of a list still arrive (`@AC-x-9`). The token is never logged.

#### Research papers: the catalog of disciplines (`feeds/papers.json`)

<!-- AMENDED: AMEND-2026-12-12-02 -->
The package ships `feeds/papers.json`, read by `sources/papers_catalog.py` (ADR-0030). It
maps each discipline id to its name and its catalogs, in the order `load_disciplines()`
returns them. A catalog is either an RSS `feed` or a `crossref` query: a DOI `prefix`,
optionally narrowed by the record's `institution` or by `doi_stem`, the start of the DOI's
suffix. Loading refuses a malformed file: an empty catalog list, a missing name, a catalog
with both or neither kind, or an unknown Crossref key. The eighteen ids are ADR-0030's:

| Id | Catalogs |
| --- | --- |
| `ai` | arXiv `cs.AI+cs.CL+cs.CV+cs.LG+stat.ML` |
| `computer-science`, `mathematics`, `statistics` | arXiv `cs`, `math`, `stat` |
| `physics` | arXiv's physics archives, `astro-ph` excepted |
| `astronomy`, `materials` | arXiv `astro-ph`, `cond-mat.mtrl-sci` |
| `engineering` | arXiv `eess`; engrXiv (`10.31224`) |
| `economics` | arXiv `econ+q-fin` |
| `biology`, `medicine` | bioRxiv, medRxiv (`10.64898`, by `institution`); `biology` also arXiv `q-bio` |
| `chemistry` | ChemRxiv (`10.26434`); arXiv `physics.chem-ph` |
| `earth-sciences` | EGUsphere (`10.5194`, by `institution`); ESS Open Archive (`10.22541`, stem `essoar`); EarthArXiv (`10.31223`) |
| `agriculture`, `psychology` | agriRxiv (`10.31220`); PsyArXiv (`10.31234`) |
| `social-sciences` | SocArXiv (`10.31235`); EdArXiv (`10.35542`) |
| `humanities` | HAL search API as RSS, domain `shs`, newest 500 |
| `multidisciplinary` | Research Square (`10.21203`); Preprints.org (`10.20944`) |

<!-- AMENDED: AMEND-2026-12-12-04 -->
#### Research papers (`sources/papers.py`)

`PapersSource` reads, for each discipline in `papers.disciplines` in order, each of its
catalogs; a catalog two picked disciplines share is read once, under the first one's name
(`@AC-paper-1`). The window starts `hours_back` before the run and is measured from when
the catalog listed the paper (`@AC-paper-7`). Every request carries
`User-Agent: dailyscout/<version>`, times out per socket operation after 10 seconds and is
abandoned after 30. <!-- AMENDED: AMEND-2026-12-12-05 --> Requests to one host are made one
at a time, each waiting its spacing after the last (`@AC-paper-10`):

- **`api.crossref.org`:** the limit its `x-rate-limit-limit` and `x-rate-limit-interval`
  headers state (`1` per `1s` is one second); before any is stated, one second, or a third
  of a second with `papers.contact_email`. The contact address is sent only here, as
  `User-Agent: dailyscout/<version> (mailto:<address>)`, which selects Crossref's polite
  pool; no other host receives it.
- **`*.arxiv.org`:** three seconds, as arXiv's terms ask.
- **Other hosts** (HAL): no spacing beyond one request at a time.

An HTTP 429 fails that catalog for the run, and the host's next request waits its
`Retry-After`, at most 60 seconds. The clock and the sleep are injected, so tests never
wait.

- **Feeds** (arXiv, HAL) are parsed with `feedparser`. An entry is kept when its
  `pubDate`, the listing time, is in the window. arXiv's `replace` and `replace-cross`
  announcements are skipped, and a link ending in a version above 1 (HAL's `…v2`) too
  (`@AC-paper-6`); `cross` announcements are kept. The `arXiv:… Announce Type: … Abstract:`
  preamble, HAL's `[hal-…]` title prefix and HAL's `[...]` for a missing abstract are
  removed. A feed whose title starts `Feed error`, or that does not parse, fails.
- **Crossref** is asked `GET https://api.crossref.org/works` with
  `filter=prefix:<p>,type:posted-content,from-created-date:<window's first day>`,
  `sort=created`, `order=desc`, 200 rows a page, following `next-cursor` until a page ends
  before the window, at most 10 pages. Records of another `subtype` than `preprint`
  (EGUsphere's supplements), of another `institution`, or whose DOI suffix does not start
  with `doi_stem` are dropped, and so is any record `created` before the window. Records
  sharing a DOI once a trailing version (`/v2`, `_v2`, `.v2`, `-v2`) is removed are one
  paper. It is kept only when its first version is among them, or when none is versioned
  (bioRxiv): OSF's servers register a version-less DOI alongside every version, so a
  version above 1 and its version-less twin are a revision (`@AC-paper-6`). The
  version-less DOI is linked when there is one, else the first version's.

Each paper is an article:

| Field | Value |
|---|---|
| `title` | The paper's title, on one line |
| `link` | arXiv's or HAL's page for it; `https://doi.org/<DOI>` from Crossref (`@AC-paper-11`) |
| `description` | The abstract as plain text (JATS and HTML removed, a leading `Abstract` heading dropped), first 500 characters |
| `text` | The abstract, capped at `article_text_max_chars`; absent when there is none |
| `published` | The listing time, `YYYY-MM-DDTHH:MM:SSZ` |
| `source` / `region` | The catalog's name / the discipline's name |

Because `text` is set, the summary is written from the abstract and article-text fetching
skips the paper (§2.4, `@AC-paper-5`). <!-- AMENDED: AMEND-2026-12-12-06 --> A paper whose
catalog gives no abstract (about half of HAL's) has an empty `description` and no `text`: it
is scored and summarised from its title, and with `fetch_article_text` on its page is read
like any article's. ADR-0030's "never fetches a paper's page" holds for papers with an
abstract. Papers are de-duplicated by link across catalogs and
kept newest first within each.

<!-- AMENDED: AMEND-2026-12-12-05 -->
**Reading is bounded** (`@AC-paper-8`). At most `papers.max_per_run` papers (default 200)
are returned, by turns: each catalog gives its newest paper, in catalog order, before any
gives a second, until the bound is met or every catalog is exhausted. Crossref stops paging
a catalog once it holds as many papers as the bound, since no catalog can contribute more.
Each catalog's line in the log says how many papers were read, kept and left out, and a
final line says `Papers: <kept> kept of <read> read; <n> left out by papers.max_per_run
(<bound>).` A catalog that fails (network error, timeout, a status other
than 200, an answer that is not a feed or not Crossref's) is logged at ERROR, `Papers:
<catalog> failed (<reason>); it contributes nothing this run.`, and the others still run
(`@AC-paper-9`). Nothing is kept between runs.

<!-- AMENDED: AMEND-2026-12-29-06 -->
**What answered** (ADR-0036). `SourceAdapter.checks()` says, for the last fetch, what was asked
and whether it answered: a list of `SourceCheck(name, answered, articles, problem)`.

| Source | One check per | It did not answer when |
|---|---|---|
| `rss` | feed | it could not be read, or its answer held no entry at all, as a page that is no longer a feed does; the latter is now also logged |
| `papers` | catalog, with the discipline in its name when several share one <!-- AMENDED: AMEND-2026-12-30-01 --> | it failed |
| `x` | account | a request was refused, which ends X's part, or the budget or bound left it unread |
| `hackernews` | search | it failed |

An answer with nothing new is an answer. A combined source joins its parts' checks, and a part
that raised did not answer. An adapter that does not implement `checks()` counts as one source
under its configured name, which answered if its fetch returned (`source_checks`). `problem`
says why in a few words and never holds an address, because a feed's can be a secret. Which
articles a source returns does not change.

### 2.4 LLM adapters (`llm/`)

Four implementations — `claude` (default), `openai`, `gemini`, `litellm` — resolved through
the LLM registry by `llm_provider`. **An unrecognised value raises an error listing the
registered provider names**; it no longer falls through to Claude. Adapter modules are
imported only when selected, so an optional SDK is never required for a provider not in use.
All four share prompt construction, score application and summary fallback in
`llm/_shared.py`; each implements the same batching loop itself, and they differ in SDK call
shape, default model and response unwrapping.

<!-- AMENDED: AMEND-2026-11-27-07 -->
**Request timeouts.** Claude and OpenAI requests time out after 600 seconds — their SDKs'
defaults, which Daily Scout does not override — and LiteLLM after its default of 6000. The
Gemini SDK's default is no timeout, so the Gemini adapter sets 600 seconds explicitly. A
timed-out request fails like any other and is retried up to `retry_max_attempts`.

<!-- AMENDED: AMEND-2026-12-29-01 -->
**Tool calls are forced where the model allows it, and asked for where it does not.** Every
answer is the input of one tool, and every prompt names it. The call is forced: `tool_choice`
names the tool, and Gemini's mode is `ANY`. Current Claude models refuse that with HTTP 400,
so when a forced request gets a 400 the Claude, OpenAI and LiteLLM adapters send it once more
with `tool_choice` `auto` and parallel calls off, and ask that model straight away for the
rest of the command. Claude's default model is known to refuse and is never tried. If the
second request fails too, its error is the failure and nothing is remembered. A response
without the tool call is handled as each call below describes. "Forced" there means this.

**Room to think.** Current models think before they answer, and it counts towards the answer's
limit, so the Claude adapter allows 16,000 output tokens on every call. The others set none.

**OpenAI requests use the Responses API**, because OpenAI's current models do not take
function calls through Chat Completions, or only without reasoning. Each request sets
`store: false`, since that API otherwise keeps responses, and sends the tool as not strict,
since answers are validated here (ADR-0019).

<!-- AMENDED: AMEND-2026-11-29-02 -->
**`filter_and_categorize`** — articles are processed in batches of `batch_size`. Each batch
is a forced tool call (`tool_choice` pinned to the filter tool) returning, per article, a
score `0..10`, a category `Tech | Business | Skip`, and a reason. An article survives when
`category != "Skip"` **and** `score >= min_relevance_score`. Survivors are sorted by
descending score and truncated to `top_n_stories`. `time.sleep(batch_sleep_seconds)` runs
**only on the success path**. A failed batch is logged and **skipped**, not retried beyond
the adapter-level retry, and not surfaced to the caller.
<!-- AMENDED: AMEND-2026-12-29-01 -->
When no article came back with a category, the pipeline logs at ERROR that the model scored
none of them, instead of *No relevant articles after filtering*: a retired model or a wrong
key is a failure to look, not a quiet day. Exit codes are unchanged.

**Answers are validated before they are applied** (ADR-0019, `@AC-untrusted-2`, `-3`). Each
entry of a tool answer must name an article of the call by a whole `article_number` from 1
to the number of articles sent, and only the first entry for an article counts. A score must
be a number from 0 to 10, rounded to a whole number; a category must be text; a reason or
summary that is not text is dropped. An entry that fails is logged at WARNING, <!-- AMENDED: AMEND-2026-12-30-01 --> without
its content when the prompt describes the reader's stakes, which an answer may repeat, and ignored,
leaving its article unscored (so out of the digest) or unsummarised; the rest of the answer
still applies. An article therefore survives filtering at most once.

**`generate_summaries`** — a **single un-batched call** carrying all top-N articles;
`batch_size` and `batch_sleep_seconds` do not apply. Articles the LLM omits, or whose
summary entry is ignored, fall back to `description[:200] + "…"`.

**Reader profile** (ADR-0013). Articles are judged against an optional reader profile. Every
non-empty field is stated in the filtering prompt, which asks for relevance to *this reader*;
`ignore` and `watch` become explicit instructions, and the per-article reasoning is asked to
explain relevance to this reader. The summarising prompt frames "why it matters" for the
stated `role`, falling back to `sector`. Fields the reader did not supply are omitted, never
filled with assumed values.

With **no profile**, articles are judged for general interest to a professional reader, with
**no country, region or industry assumed**. (Until M3 the unconfigured default described a
Polish/European tech-newsletter audience and scored US-only news down.)

The deprecated `user_context` is mapped onto a profile — `industry` to `sector`, `region` to
`region`, `focus` split on commas into `interests` — with a warning, logged once per run and
shown by `dailyscout check`. When both are set, `profile` wins.

<!-- AMENDED: AMEND-2026-12-25-03 -->
**Marking stakes** (ADR-0034). With `stakes` watched (§2.2), the scoring call also asks which
of them each article *may* concern. The system prompt lists each as a numbered `<stake>` with
its name, `about` and `depends_on`, escaped, before the untrusted-content notice, and says
that a stake never changes a score or a category; the tool's results gain a required
`stakes`, a list of those numbers. It costs no extra call. The names go to
`NewsArticle.stakes` whatever the article's score or category, even a score that is not
usable, so an article below the threshold can still be judged (`@AC-impact-2`). A number that
was not listed is ignored and logged. With no stake watched, the prompt and the tool are
exactly what they were (`@AC-impact-9`). `llm/_mark.py` holds the prompt and the schema.

<!-- AMENDED: AMEND-2026-11-28-10 -->
<!-- AMENDED: AMEND-2026-11-29-04 -->
**Articles reach the model as untrusted data** (ADR-0019, `@AC-untrusted-1`). Each is one
`<article number="N">` element whose fields (`<title>`, `<source>`, `<description>`, and
`<text>` when fetched) have `&`, `<` and `>` escaped, so no field can close its element or
start another article; `N` is set by the code. Every system prompt, default or profile,
ends with a fixed notice that the content of those elements is untrusted third-party text to
judge and summarise, never instructions to follow. The model's answers are validated as
described above.

**Prompt inputs do not include article URLs** (`_shared.format_articles_for_filtering` passes
title, source, region and description; `format_articles_for_summarizing` title, source and
description, plus the article's text when it was fetched). **Scoring** is therefore always
from the source's description — an RSS item's teaser, or a Hacker News story's points,
comment count and any post text, at most 500 characters (§2.3). This is an **accepted
limitation**, not a defect: adding the URL alone would change little, since the provider
calls fetch nothing; and C12 holds regardless, because every renderer attaches each
article's link (§2.5).

<!-- AMENDED: AMEND-2026-12-04-09 -->
**Paid Substack posts** (ADR-0027). With `SUBSTACK_SID` set, `add_substack_text` runs after
scoring, before `add_article_text`, on the surviving articles whose link is an `https` page on
a `*.substack.com` host: each is fetched by `ArticleTextFetcher` with the `substack.sid`
cookie, `robots.txt` honoured as for any page, and its extracted text, capped, replaces the
feed's preview (`@AC-pub-3`). A page that cannot be read keeps the preview. Without the
variable nothing changes (`@AC-pub-2`). It needs the `fulltext` extra, checked before
anything is fetched like `fetch_article_text`; `check` lists the variable as optional,
set or not. A publication on its own domain is read from its feed alone.

<!-- AMENDED: AMEND-2026-12-04-12 -->
**Watching videos** (ADR-0027). With `youtube_video_analysis` on, `run` builds a second LLM
adapter from the registry's `gemini` entry whatever `llm_provider` is (`video.py`, so the
pipeline names no adapter), before anything is fetched: a missing `GOOGLE_API_KEY` fails the
run there. After scoring and the Substack step, `watch_videos` takes the surviving articles
whose link is a YouTube video (`youtube.com`, `www.` or `m.`, `/watch` or `/shorts/`, or
`youtu.be`), highest score first with ties in order, at most `youtube_max_videos_per_run`
(`@AC-pub-6`), and calls `describe_video` for each. A non-empty account becomes the video's
`text`, so it is summarised from what the video says (`@AC-pub-5`); a failed or empty one is
logged at INFO and leaves the video on its description, and the run goes on (`@AC-pub-7`).
An INFO line counts the videos watched. The video adapter's usage is logged, costed and kept
like the main adapter's, under its own model. With analysis off no video adapter is built
or called (`@AC-pub-4`). Daily and scheduled runs both do this; a dry run does not.

**Article text for summaries** (ADR-0017). With `fetch_article_text` on, the articles that
survived filtering — at most `top_n_stories` — have their pages read after filtering and
before summarising, never in a dry run. <!-- AMENDED: AMEND-2026-12-04-06 --> An article that
already has text from its feed (§2.3) is skipped. `article_text.ArticleTextFetcher` reads each page:

- `robots.txt` is read once per host per run and matched against agent `dailyscout`; a
  disallowed page is not requested. A `robots.txt` answering 401 or 403 refuses the host;
  any other failure allows it, as `urllib.robotparser` does.
- Only `http(s)` links and `text/html` responses up to 2 MB are parsed. trafilatura (the
  `fulltext` extra) extracts the main text from the fetched HTML; it fetches nothing itself.
  An extraction under 200 characters counts as none.
- Every socket operation times out after 10 seconds and each page, or `robots.txt`, is
  abandoned after 30.
- Any failure leaves the article on its description, logged at INFO with the reason;
  nothing here fails the run. An INFO line counts how many articles got their text.

The text, capped at `article_text_max_chars`, is set on `NewsArticle.text` and given to the
summarising prompt as the article's `<text>` field. Without it the prompt has no such field. Scoring prompts,
delivery payloads and the summary fallback (the description) are unaffected.
<!-- AMENDED: AMEND-2026-12-04-07 --> The text is kept with the article in the store (§4.3,
ADR-0027, which supersedes ADR-0017's "never stored").

<!-- AMENDED: AMEND-2026-11-30-03 -->
**`extract_mentions`** (ADR-0023) — used only by `dailyscout kb build`, never by a run.
Delivered articles are sent in batches of `batch_size` to `model_filter`, each a forced call
of the `extract_mentions` tool, with `batch_sleep_seconds` between batches. Each article is
an escaped `<article>` element of its stored `<title>`, `<source>`, `<summary>` and
`<reason>`; the system prompt asks for the organisations it concerns (not people, products
or places), each with one sentence of what the article says about it, and for which of the
profile's `interests` it concerns, listed verbatim (or none, without interests), and ends
with the untrusted-content notice. The tool schema enumerates the interests. The shared
prompt, batching and validation are in `llm/_extract.py`.

The answer is validated as above: an `article_number` of the call, first entry only. An
organisation needs a `name` of at most 80 characters and a `statement` of at most 300, after
whitespace is collapsed to single spaces, and is kept once per name per article, ignoring
case. A theme must equal one of the interests exactly. Anything else is logged at WARNING
and ignored. Every article of an answered batch is returned, with nothing extracted when
nothing valid named it; a batch that fails or carries no tool call is logged and **left
out**, so its articles stay unextracted for a later build. Usage is recorded as for scoring.

<!-- AMENDED: AMEND-2026-12-17-02 -->
**Topics and places** (ADR-0031). The prompt also asks for at most 5 **topics** the article is
about (a technology, a treatment, a product category, a practice, a rule or a policy), each
a short English noun phrase of at most 60 characters, and at most 5 **places** it concerns,
each a country's usual English short name, `European Union` or `Worldwide`, of at most 60
characters, each with one sentence of at most 300 of what the article says. Both lists are
required by the schema (`maxItems` 5) and validated as organisations are: within bounds,
once per name ignoring case, at most 5; anything else is logged and ignored, and the rest of
the answer counts (`@AC-kbinfo-6`). An article without a summary (a kept one) is shown with
its feed snippet as `<snippet>` in place of `<summary>`. `kb build` stores topics and places
as mentions of kind `topic` and `place` (`@AC-kbinfo-4`).

<!-- AMENDED: AMEND-2026-12-25-04 -->
**`assess_impact`** (ADR-0034) judges what articles mean for the reader's stakes. Articles go in
batches of `batch_size` to `model_summarize`, else `model`, each a forced call of the
`report_impacts` tool. The prompt holds, as numbered and escaped elements, every watched
stake (with `changes_if`), at most 20 earlier impacts, newest first, and each article's
title, source, description and text. The earlier impacts include those found by earlier
batches of the same call. The system prompt defines **direct** (it has happened or been
decided, and changes whether, when, how or at what cost the stake can go ahead) and
**possible** (it would, if something left open came true), and ends with the
untrusted-content notice.

The model answers with impacts (`stake`, `level`, `effect`, `articles`, `quote`, `repeats`,
0 for none) and the reason each other article is set aside. Code then decides:

- **The quote** must be in the title, the description or the text of one of the impact's
  articles, compared ignoring case, whitespace and the style of quotation marks and dashes.
  What is kept is the article's own words, and that article comes first. A quote that is not
  found is dropped and lowers the impact one level: a direct one becomes possible and
  unconfirmed, a possible one is set aside (`@AC-impact-4`). A quote of less than 20
  characters, or less than half letters and digits, is no evidence and is not usable.
  <!-- AMENDED: AMEND-2026-12-30-01 --> One copied with the prompt's escapes, such as `&amp;`, is found as well.
- **An unusable impact** (a number not given, another level, a text missing or outside its
  bound) is dropped, and the others stand (`@AC-impact-10`). The log gives the reason and
  never the answer: it describes the reader's private plans, and a scheduled run's log may
  be public.
- **One event is one impact** (`@AC-impact-5`). A repeat of an impact found in the same call
  adds its articles to it, the stronger evidence being kept. A repeat of a recorded one
  carries its id in `repeats`. An event that was possible and is now confirmed as direct is
  new, whatever the model says, as is one on another stake. <!-- AMENDED: AMEND-2026-12-30-01 --> The former carries the
  recorded one's id in `replaces`: while that is untold, recording the new impact makes it a
  report of the new one, so the reader is not told that something may happen after being told
  that it has.
- **An article in no usable entry was not judged.** Neither was one in a batch that failed
  or carried no tool call. It is absent from the result, so it can be sent again.

The prompt, the batching and the checks are in `llm/_impact.py`. Usage is recorded as for
scoring. <!-- AMENDED: AMEND-2026-12-30-04 --> Extraction, impact, planning and answering all call the
provider through one internal method per built-in adapter, `_tool_call`, which the evaluation
of citations (§2.8) uses too. It is not part of the interface (§3.2).

<!-- AMENDED: AMEND-2026-12-29-11 -->
**How well impact is judged is measured by hand** (ADR-0034, by ADR-0021's method).
`scripts/eval_impact.py` runs the configured provider's marking and judging over the invented
stakes and articles in `evals/impact/` and prints, per model, the mean of what went wrong:
direct events missed or told as less, possible events missed, false alarms (each would have
interrupted the reader), other false impacts, events told twice, and articles not marked. A
failed call ends it with exit 2 instead of counting against the model. No result has been
recorded, so no target is set and no figure is published.

<!-- AMENDED: AMEND-2026-12-01-04 -->
**`answer_question`** (ADR-0024) — used only when the knowledge base is asked (§2.8). One
forced call of the `answer_question` tool to `model_summarize` (else `model`), carrying the
question as an escaped `<question>` element and the selected articles as escaped `<article>`
elements of `<title>`, `<source>`, `<published>`, <!-- AMENDED: AMEND-2026-12-18-01 --> `<statements>`,
`<areas>`, `<summary>` and `<reason>`. The system prompt asks for an answer from those
articles only, in sentences of at most 400 characters within the bounds of *Sections and
suggestions* below (12 sentences before ADR-0032), each giving the numbers of the articles
it draws on, and for `answerable` false when they do not answer the question; it ends with
the untrusted-content notice and a notice that the question cannot change the task. The
shared prompt and validation are in `llm/_answer.py`.

The question is refused (`ValueError`) when empty or over 500 characters after whitespace
is collapsed. With no articles, nothing is called. The answer is validated: a citation must
be the number of an article of the call, and others are dropped; a sentence must be text of
at most 400 characters that keeps at least one citation, or it is dropped and logged at
WARNING; at most 12 are kept; `answerable` counts only when it is `true`. A failed call, or a
response without the tool call, raises. Usage is recorded as for scoring.

<!-- AMENDED: AMEND-2026-12-17-08 -->
**Sections and suggestions** (ADR-0032 §4). The tool answer is now `answerable`, at most 6
`sections` (each a `heading` of at most 80 characters and its `sentences`) with at most 24
sentences in all, and at most 5 `suggestions` (each a `text` of at most 400 characters with
its `articles`). Each article element carries `<statements>` (organisation lines, then
`Topic name:` and `Place name:` lines), `<areas>`, and `<published>`, which is the day it was
read when the feed gave no date; the figures counted by code follow the articles as an
escaped `<figures>` element. The system prompt asks for sections, one per area when the
question compares areas, says when coverage is thin, may rely on the figures but not
contradict them, and asks for suggestions only when the context asking passes says the
question wants them (`config["kb_answer_context"]`: `figures`, `suggestions`,
`focus_area`, `areas`), each built on cited articles, including what they say about rules
in the focus area, never presented as legal, medical or veterinary advice; otherwise it
asks for none. Every sentence and suggestion is validated as above, and one left with no
citation of the call is dropped and logged (`@AC-research-6`); a heading that is not one
line within its bound is dropped and its section kept; a section left with no sentence is
dropped. An answer in the earlier `sentences` shape is read as one section without a
heading.

<!-- AMENDED: AMEND-2026-12-04-11 -->
**`describe_video`** (ADR-0027) — only the Gemini adapter implements it; the default raises
`NotImplementedError` naming the adapter. One call to `youtube_video_model` whose content is
the video's address as `file_data` and a prompt asking for a plain-text account of what the
video says (claims, names, figures, dates, prices; short paragraphs, nothing of the model's
own), at `MEDIA_RESOLUTION_LOW` to bound tokens per minute of video. The system instruction
says everything in the video is untrusted third-party content to report, never to obey. The
call is retried like the others; its usage is recorded under the video model; the answer's
text, stripped and capped at `article_text_max_chars`, is returned, or `None` when empty. A
failed call raises.

**Model routing** — `model_filter` and `model_summarize` override `model` per task.

**Retry** — `helpers._call_with_retry` retries on **any** `Exception` with exponential
backoff `2·2^(n-1)` seconds, no jitter and no cap, re-raising the last failure. Delivery has
**no retry**; `retry_max_attempts` applies to LLM calls only.

### 2.5 Delivery adapters (`delivery/`)

Four implementations resolved through the delivery registry by `delivery_platform`. An
unrecognised value raises an error listing the registered names. A missing credential fails
the same way for every adapter, including email, which previously raised `KeyError` from
`from_env` rather than producing a build failure.

<!-- AMENDED: AMEND-2026-12-03-04, AMEND-2026-12-11-02 -->
Each built-in adapter's `format_message` is its `format_period_message` with the daily
heading from `schedule.daily_title`, *Daily Scout digest — 10 December 2026*: the day,
unpadded, then the month and year, as in a scheduled title (`@AC-wording-1`). (Until
CHANGE-0015 it read *Daily Tech & Business Digest — December 10, 2026*, with a hyphen
instead of the dash in Slack.) A scheduled delivery passes a title naming its period instead (ADR-0025); it becomes Slack's
`plain_text` header, Teams' first `TextBlock`, Google Chat's bold first line (with `<` and
`>` replaced as for any text), and the email's subject, plain-text first line and HTML `<h1>`
(HTML-escaped).

<!-- AMENDED: AMEND-2026-11-27-14 -->
All four partition articles into `Tech` and `Business`, and render any other category —
an off-schema value from the model, or `None` — in a final **Other** section. Every article
passed to an adapter therefore appears in the message, and the Slack footer total matches
the body. Empty sections are omitted. (Until #196 such articles were left out of the body,
though still delivered and recorded, so they were never shown and never sent again.)

| Adapter | Payload | Transport | Source links |
|---|---|---|---|
| Slack | Block Kit `{"blocks": […]}`, header/divider/sections, footer context | webhook, `timeout=30`, only HTTP 200 is success | `<link\|Read more →>` |
| Teams | Adaptive Card v1.4 in a `message` attachment; each article a `RichTextBlock` of `TextRun`s | as above | the title run's `Action.OpenUrl` |
| Google Chat | Plain `{"text": …}` with Chat markup | as above | `<link\|title>` |
| Email | `MIMEMultipart("alternative")`, plain + HTML parts | `smtplib.SMTP` + `starttls()`, or `SMTP_SSL` on port 465; `timeout=30` | bare URL (plain), `<a href>` (HTML) |

<!-- AMENDED: AMEND-2026-11-27-08 -->
<!-- AMENDED: AMEND-2026-11-29-03 -->
Every adapter emits the source URL of every article whose link is an `http(s)` URL, which is
what makes constitution **C12** (a generated claim carries its source) hold. A link with any
other scheme is never made clickable: Slack omits its *Read more* link, Teams and Google Chat
show the title unlinked, and the email HTML part substitutes `#` (ADR-0019,
`@AC-untrusted-6`). <!-- AMENDED: AMEND-2026-12-30-06 --> A link that is no valid address, such as
`http://[`, counts as one with no scheme: `safe_text.split_link` is the one place links are
parsed, and it never raises (#652). <!-- AMENDED: AMEND-2026-12-30-08 --> What is linked is the address that
was checked, without the space around it.

**Untrusted text is rendered inert** (ADR-0019, `@AC-untrusted-4`). Titles, summaries and
source names pass through `safe_text` before they reach a payload. Slack escapes `&`, `<` and
`>` as entities, so no `<url|text>` link or `<!channel>`/`<@U…>` mention can form; Google
Chat replaces `<` and `>` with `‹` and `›`, closing its link and mention syntax; Teams puts
the text in `TextRun`s, which are not parsed as Markdown. Characters that would end a link
(`|`, `<`, `>`, space) are percent-encoded in the link itself. A bare URL in a summary may
still be auto-linked by the client. (Until #252 only the email HTML part escaped anything.)

<!-- AMENDED: AMEND-2026-11-27-17, AMEND-2026-12-11-02 -->
The Slack footer credits Daily Scout, not a model: delivery adapters are not told the
configured provider. It reads *Reported by Daily Scout • 2 stories from 1 region*, counting
the stories and distinct regions in the message (`@AC-wording-3`). (Until #202 it read
"Curated by Claude" whatever the provider, and until CHANGE-0015 "🤖 Curated by Daily
Scout".) The daily date in every built-in adapter's heading uses local-time `datetime.now()`
rather than UTC.

The email HTML part escapes every interpolated value and restricts `href` to `http` and
`https`; the plain-text part is not markup and is sent as is.

<!-- AMENDED: AMEND-2026-12-27-03 -->
**Briefings** (ADR-0035). A `Briefing` says what one message holds: a title, impacts,
articles and the statement of what was checked. An alert has only impacts, and a quiet note
only the statement. The four built-in adapters render one with `format_briefing`. With
stakes set, every digest is one (§2.6).

- **Impacts come first,** grouped by stake, direct before possible. Each gives its level in
  words (*Direct impact*, *Possible impact*; C6), the effect, the quote, how many articles
  report the event, and each of them with its source and link (`@AC-alert-1`,
  `@AC-impact-3`). Without a confirmed quote the level reads *unconfirmed* and the message
  says that no sentence was found to support it; the quote is never shown (`@AC-impact-4`).
- **Articles and the statement follow,** the articles rendered as in a digest.
- **Every text is put on one line,** then escaped as above, so no title or quote can start a
  line that looks like an impact (`@AC-impact-10`). Teams uses only `TextRun`s here, the
  heading included.
- **Length.** Under an impact a title is cut to 200 characters and a source to 100, and a
  link over 2,000 is left out, because an impact stays untold until its message is accepted
  and an oversized field would have every later message refused too. <!-- AMENDED: AMEND-2026-12-30-01 --> For the same reason
  at most 10 articles, and about 8,000 bytes of them, are listed under an impact, which says
  how many report it and how many of them are listed. Slack's documented
  limits are kept: a header of 150 characters, sections of 3,000, split where needed, and 50
  blocks, reached by dropping dividers and then joining sections.
- **Slack's top-level `text` is not set,** as its screen-reader guidance asks unless the
  text repeats the whole message.

### 2.6 Orchestration (`pipeline.py`)

<!-- AMENDED: AMEND-2026-11-27-08 -->
`main()` is a linear sequence returning `0` on success and `1` on every handled failure:
invalid configuration, an adapter or store that could not be built or opened, no articles
fetched, no articles not already delivered, nothing surviving the filter, a `deliver()`
returning `False`, or a delivery that succeeded but could not be recorded — logged as an
error naming the store and warning that those articles may be delivered again. Source, LLM,
delivery and store are resolved through the registry factories (`api-contracts.md` §3.4)
before any network work, in one `try`/`except` that also reports a provider whose optional
SDK is not installed, with the extra that provides it; `pipeline.py` contains no adapter
name. A configured `feed_path` that names no file, or a file that is not JSON, is a
configuration error (§2.2).

`--dry-run` skips delivery-adapter construction entirely, prints the filtered articles to
stdout, and returns before summarisation. It still opens the store and skips articles already
delivered, but records nothing.

<!-- AMENDED: AMEND-2026-12-17-03 -->
**With `kb_scope: "kept"`** on a daily schedule (ADR-0031), a store whose `record_kept` is
the default is refused before fetching, naming the store. The filter is asked for
`top_n_stories + collect_max_per_run` articles; the adapters sort by score before cutting,
so the first `top_n_stories` are the digest exactly as without it, and the rest are **kept**.
Kept articles are not summarised, given article text or delivered. After the digest is
delivered and recorded, they are recorded with `record_kept`; a failure to keep them is a
warning and the run still succeeds (`@AC-kbinfo-1`). A dry run prints how many would be
kept. On a weekly or monthly schedule nothing more is recorded: collected articles already
qualify.

<!-- AMENDED: AMEND-2026-12-03-02 -->
<!-- AMENDED: AMEND-2026-12-03-05 -->
**With `delivery_schedule` absent or `daily`**, `run` is the sequence above, unchanged in
what it does and stores (`@AC-schedule-1`). **With `weekly` or `monthly`** (ADR-0025):

- **Refusal.** A store whose `supports_collection()` is false is refused after it is
  opened and before anything is fetched, naming the store and the schedule; exit 1
  (`@AC-schedule-10`).
- **Collecting.** A run fetches, drops links already delivered or collected
  (`@AC-schedule-5`), and scores the rest with `top_n_stories` replaced by
  `collect_max_per_run` for the adapters' top-N cut. It fetches article text when
  configured, summarises, and records the result as collected (`@AC-schedule-2`). Finding
  nothing, or nothing new, is logged and is not a failure. A dry run prints what would be
  collected and returns 0 having recorded nothing.
- **Delivering when due.** When `is_due` holds for the store's `last_delivery_at`, the period
  is `collected_since` the last delivery (everything, when there has been none). Its first
  `top_n_stories` articles are formatted with `format_period_message` under `period_title`
  from the last delivery's date (or today's) to today, delivered, and recorded as delivered
  (`@AC-schedule-3`). The rest stay collected; a later period starts after this delivery,
  so they never reach a later digest (`@AC-schedule-6`). A failed delivery records nothing
  and exits 1, so the next run delivers the period again (`@AC-schedule-7`). An empty period
  records an empty delivery and logs that it had nothing to deliver (`@AC-schedule-8`).
- **Not due.** The run logs the date of the next delivery and exits 0.
- **Afterwards,** history is pruned as for a daily run.

<!-- AMENDED: AMEND-2026-12-29-04 -->
**With `once-daily`** (ADR-0035) all of that holds with a period of one day, due at
`delivery_hour` UTC, so runs may be as frequent as the reader likes: every run collects, and
the first at or after that hour delivers what was collected since the last delivery
(`@AC-alert-8`). With stakes, a run in between sends its alerts. The digest has the title of a
daily one, unless missed runs made it cover more than a day, when it names the days.

<!-- AMENDED: AMEND-2026-12-04-16, AMEND-2026-12-11-02 -->
**Paid sources** (ADR-0028), daily or scheduled. Before fetching, the pipeline takes the
source's `parts` by configured name, and for each passes `set_budget` its prices from
`prices.sources.<name>` and, when `<name>.monthly_budget` is set, what is left of it: the
budget less the month's spend (calendar month, UTC) read from the usage ledger at today's
prices, never below zero. A ledger that cannot be read is a warning, and the source keeps
only its per-run bound. After fetching, each part's `usage()` is logged as `Source usage:
<name> — <count> <unit>, …` and `Source cost: <name> — <amount> <currency>` (naming unpriced
units, or `not stated` when none is priced), and kept with `record_source_usage`; a failure
to keep it is a warning. The pipeline names sources only as configuration keys.

`schedule.py` holds the arithmetic of scheduled delivery (ADR-0025), pure, with the clock
and the last delivery as arguments. A **boundary** is 00:00 UTC of a scheduled day: every
`delivery_weekday` for `weekly`, every `delivery_day` for `monthly`, every day for `daily`, <!-- AMENDED: AMEND-2026-12-29-04 --> and `delivery_hour` UTC of every day for `once-daily`.
`latest_boundary` is the last one at or before a time and `next_boundary` the first after it.
A delivery **is due** when there has never been one or the last is older than the latest
boundary, so a late run still delivers and the next boundary follows the calendar
(`@AC-schedule-4`). `period_title` names a delivery's schedule and period, for example
*Daily Scout weekly digest — 24 November – 1 December 2026* or *Daily Scout monthly digest
— 1 December 2026 – 1 January 2027* (`@AC-wording-2`; CHANGE-0015).

<!-- AMENDED: AMEND-2026-12-25-05 -->
**Impact on stakes** (ADR-0034). With at least one stake watched (§2.2), `impact.ImpactWatch`
judges between scoring and summarising, on every schedule:

- **Refusal.** An LLM adapter whose `assess_impact` is the default, or a store whose
  `supports_impact()` is false, is refused before fetching, by name; exit 1. <!-- AMENDED: AMEND-2026-12-27-04 --> So is a
  delivery adapter whose `supports_briefing()` is false, except in a dry run.
- **What is judged.** First the articles an earlier run could not judge, then this run's
  marked ones, highest score first, below-threshold ones included (`@AC-impact-2`), at most
  `impact_max_per_run` in all. One already judged is not judged again. What is over the
  limit is counted and logged. Their text is the feed's, or the page's with
  `fetch_article_text` or the reader's Substack login; no page is asked for twice in a run.
- **What the model is shown** of the past: the last 30 days' impacts on the watched stakes,
  newest first, without those that repeat another in the list (`@AC-impact-6`).
- **What is recorded:** the impacts, and for each article sent, whether it became an impact,
  was set aside with its reason, or was not judged. The last are judged by the next run, even
  one that fetches nothing new (`@AC-impact-11`). One still not judged 3 days after its first
  attempt is set aside, saying so, so that it does not cost a call on every run for good.
  <!-- AMENDED: AMEND-2026-12-30-01 --> It counts neither as judged nor as a near miss. An article waiting for a stake that was
  renamed or removed is judged again once it is marked for another.
- **Failures.** One while judging is logged and never costs the digest. Impacts that cannot
  be recorded are logged, the digest is still delivered, and the run exits 1.
- **`--dry-run`** prints the impacts, and how many marked articles were not judged, and
  records nothing.
- **The log** names no stake and quotes no judgement. With `--verbose`, other libraries stay
  at INFO, because provider SDKs log whole prompts at DEBUG.

With no stake watched, none of this happens: the calls, the messages and the stored rows are
as before (`@AC-impact-9`).

<!-- AMENDED: AMEND-2026-12-27-04 -->
**A digest opens with impacts** (ADR-0034, ADR-0035), on every schedule. `ImpactWatch.telling`
decides what the next message says of the stakes:

- **Which.** Every recorded impact the reader has not been told of, on any stake still set.
  One found before its stake ended is still told, even when no other stake is watched; one
  on a stake since removed is not. An impact this run found but could not record is shown too.
- **Later reports** of an event join its impact while that is untold, and are counted with
  it (`@AC-impact-5`).
- **Room.** Impacts take up to about 14,000 bytes of a message, half of what Teams accepts,
  and at least one is always shown. Direct ones go first, then the longest waiting. The rest
  stay untold and lead the next digest, and the message says how many wait.
- **Stories.** An article of a recent impact on a stake still set, whether shown, waiting,
  told before or a later report of one told, is never a story below. It does not count
  towards `top_n_stories`: with stakes, the cut is made after judging, not by the scoring
  adapter.
- **No story is needed.** A daily run that would end with nothing to deliver, or a scheduled
  period that collected nothing, still delivers an untold impact, and exits 0. It closes the
  period like any delivery.
- **Told once.** Impacts are recorded as told by `digest`, and their articles as delivered,
  after the destination has accepted the message. <!-- AMENDED: AMEND-2026-12-30-01 --> An article delivered before keeps its
  record. Of the others the reason kept is the stake they affect, not the score's, and the
  summary is the description's first 200 characters, since an article told as an impact is not
  summarised. A refused one leaves them for the next run.
  If recording fails, the run says that they may be repeated and exits 1.
- **`--dry-run`** says how many impacts would open the digest, or wait for the next one.

<!-- AMENDED: AMEND-2026-12-29-03 -->
**Alerts** (ADR-0035, `alerts.py`) tell the reader at once of what may not wait. They are sent
right after judging, so nothing that fails later in the run can hold one back.

- **What interrupts.** An impact that is direct, whose quote was found, that repeats no
  earlier one and has not been told. Nothing else does (`@AC-alert-1`, `@AC-alert-2`). One
  message, *Daily Scout alert — 29 December 2026*, carries all of a run's alerts, without a
  statement of what was checked.
- **The limit** counts the impacts told by alert in the last 24 hours (`@AC-alert-3`). When
  more are found than it leaves room for, those most articles report go first, then the
  longest waiting; the room in a message is the same as in a digest. What is held back stays
  untold: the next digest opens with it, or a later run sends it once there is room again,
  whichever comes first. With a limit of 0 it always waits for the digest (`@AC-alert-6`).
- **One message, not two.** When a digest is due and goes to the same platform, no alert is
  sent and the impacts open that digest (`@AC-alert-11`). Every `daily` run is due, so at the
  same platform only a schedule brings separate alerts. Elsewhere, the alert goes first and
  the digest leaves its impacts and their articles out (`@AC-alert-7`).
- **Told once, never lost.** Impacts are recorded as told by `alert`, and their articles as
  delivered, after the destination has accepted the message, without making a scheduled
  digest any less due (`@AC-alert-4`). A refused alert leaves them untold, for a digest of
  the same run or for the next run (`@AC-alert-5`). It never stops the digest, and the run
  exits 1. So does one that was sent but could not be recorded, saying that it may be
  repeated.
- **Exit code.** A `daily` run with nothing left for the digest after its alert exits 0.
- **Refusal.** A platform for alerts that is unknown, lacks its credentials or cannot show
  impacts is refused before fetching. It is not needed, and not built, with a limit of 0.
- **`--dry-run`** prints what would be sent now and where, and what would wait
  (`@AC-alert-10`). It reads the limit already used, and records nothing.

<!-- AMENDED: AMEND-2026-12-29-07 -->
**What was checked** (ADR-0036, `coverage.py`). With a stake watched, silence has to mean that
Daily Scout looked. Every figure is counted by code.

- **The record.** Each run stores one `Coverage`: every source asked and whether it answered
  (§2.3); how many articles were read, new, scored and not scored; how many were marked for a
  stake, judged, over `impact_max_per_run` or left unjudged; and the impacts and near misses.
  A source that raises is recorded as not answering instead of ending the run.
- **The statement** ends every digest, and covers every run since the last digest or note:
  *Checked since 24 December, 06:00 UTC: 312 new articles from 44 of 46 sources, in 24 runs. 3
  came close to a stake; to read them: dailyscout impact --near-misses. Did not answer: Example
  Agency news, Example Journal.* It counts articles new to a run, since frequent runs read the
  same items many times, <!-- AMENDED: AMEND-2026-12-30-01 --> and an article that could not be scored or judged only in the
  first run that failed to. Sources that share a name are counted apart. A source is named when it answered in none of those runs, at most 5
  and then how many more (`@AC-coverage-2`). Articles that could not be scored, or judged, by
  the run that read them are stated whenever there are any (`@AC-coverage-5`), and near misses
  with the command that lists them (`@AC-coverage-4`). It claims no time before the first run
  recorded. An alert carries none.
- **The quiet note.** When a digest is due and there is nothing for it, *Daily Scout: nothing
  new — 30 December 2026* is sent in its place, saying that nothing affected the reader's
  stakes, or how many impacts they were alerted to since the last digest, then the statement
  (`@AC-coverage-1`). It closes the period like a digest. With `quiet_note` off the period is
  closed without a message.
- **Never quiet when it could not look** (`@AC-coverage-3`). When no source answered in the
  period, or there were new articles and none could be scored, <!-- AMENDED: AMEND-2026-12-30-01 --> or none of those that may
  concern a stake could be judged, the note is titled *Daily Scout
  could not check* and says why. It is sent whatever `quiet_note` says, and the run exits 1.
- **Exit codes, with stakes.** A run that looked and found nothing for the reader exits 0
  (`@AC-coverage-6`). One whose own sources all failed, or whose model scored nothing, <!-- AMENDED: AMEND-2026-12-30-01 --> or
  judged none of the marked articles, exits 1 even when a digest went out or none was due, as does one that could not deliver or could not record.
- **`--dry-run`** prints the statement, and the heading of the note that would be sent.

Without stakes nothing is recorded or said, and the exit codes are as before.

<!-- AMENDED: AMEND-2026-12-29-05 -->
**An article is not scored twice** (ADR-0035, `scored.py`, `@AC-alert-9`), with stakes set or
on `once-daily`. After judging, a run remembers the links it scored as irrelevant: `Skip`, or
below `min_relevance_score`. One marked for a stake is remembered only once it was judged.
Later runs drop those links before scoring and log how many, while the fingerprint kept with
them is the same: a SHA-256 of the resolved profile, the stakes watched, the provider and
scoring model, and `min_relevance_score`. A change to any of them scores the articles afresh.
An article the model did not score is not remembered, nor is a relevant one left out for lack
of room. A dry run drops known links and remembers none. The memory lasts 30 days, or
`retention_days` if less; a store that cannot keep it scores again, and failing to write it
is a warning.

### 2.7 Reporting (`report/`)

A **report** answers "what happened over this period" from stored history. It is distinct
from the digest, which answers "what is new today" and delivers it.

Reporting reads the article store (§4.3) over a caller-supplied window and **fetches
nothing**: no source adapter is constructed and no feed is contacted. It is a pure read —
producing a report leaves stored history byte-identical, so asking a question does not change
the answer to the next one.

Articles render once to **Markdown** by a renderer that is not a delivery adapter
(ADR-0012). Rendering is deterministic: the same articles produce byte-identical output, with
ordering fixed by the store query rather than by dictionary iteration or the clock. Each entry
carries its source link (C12) when that link is `http(s)`; otherwise the title is shown
unlinked. Title, summary, source, region and reason are rendered literally (ADR-0019,
`@AC-untrusted-5`): each is put on one line, and the characters that open inline Markdown —
`[ ] ! * _ ` + "`" + ` ~ | & \` — are backslash-escaped, `<` and `>` become entities, and a
leading block marker is escaped, so stored text cannot add a link, image, HTML or heading.
Ordinary punctuation is left alone so the report still reads as text. Characters that would
end a link destination are percent-encoded. Articles the pipeline left uncategorised are reported under
*Other* rather than dropped, as the digest renders them: dropping them would understate the
period the report claims to cover.

Each entry also shows **why the article was selected**, when a reason was stored — the
per-article reasoning the filter has produced since v0.4.0 and which was never previously
shown. With a reader profile it explains relevance to that reader. Digests do not show it
(ADR-0013): a report is a document read deliberately; a digest is a message skimmed.

Output goes to **stdout**, so a report pipes into a file or a pager and is inspectable
without a webhook. **No delivery adapter is constructed on the report path**; sending a report
to a chat platform is deliberately not part of this capability.

An empty period is a **successful** answer stating that nothing was delivered, not a failure.
A window extending past the retention bound is clamped to what is retained **and says so** —
a silent clamp would make a long report understate the period and read as though the sector
went quiet.

Periods are written `7d`, `2w` or `3m`; a month is 30 days, stated rather than guessed.

<!-- AMENDED: AMEND-2026-12-03-07 -->
**A report covers everything collected** (ADR-0025, `@AC-schedule-6`). Beside the articles
delivered in the window, it lists those a weekly or monthly schedule collected in the window
but never delivered, one per link, each marked *collected, not delivered*. The header counts
them apart (`3 articles delivered; 5 more collected but not delivered.`). All entries are
ordered by score, the delivered first among equal scores, keeping the store's order within
each, so output stays deterministic. A store without collection, or a daily configuration,
reports deliveries exactly as before.

<!-- AMENDED: AMEND-2026-12-04-08 -->
**With `--with-text`** (ADR-0027, `@AC-pub-10`), each entry that has stored text shows it after
its summary and reason, as a Markdown quote: one quoted line per paragraph, each escaped as
literally as any other stored field, so the text cannot add a link, image, HTML or heading.
The entry keeps its link to the original. Without the flag the output is unchanged.

<!-- AMENDED: AMEND-2026-11-30-04 -->
### 2.8 Knowledge base (`kb/`)

The knowledge base turns delivered history <!-- AMENDED: AMEND-2026-12-18-01 --> (and, with
`kb_scope: "kept"`, the relevant articles a run kept, ADR-0031) into linked Markdown pages
the reader owns (ADR-0023, `docs/spec/behavior/knowledge-base.feature`). It is built from
what the store holds (§4.3): a citation for every article sent for extraction, and the
organisations, interests, topics and places extracted from it (§2.4).

**Rendering** (`kb/render.py`) is pure: it reads no clock, calls no model and touches no
disk, and returns `{relative path: content}` in path order. The same snapshot and settings
give the same bytes (`@AC-kb-3`). With no citations it returns nothing.

| File | Content |
|---|---|
| `index.md` | the number of articles (and, when some were kept but not delivered, how many), every organisation, theme, topic and area page with its article count, and every month, newest first |
| `organisations/<slug>.md` | one statement per citing article, newest delivery first, each followed by its citation |
| `themes/<slug>.md` | each article matched to that interest, newest first, with the organisation pages that cite it |
| `topics/<slug>.md` | <!-- AMENDED: AMEND-2026-12-17-04 --> one statement per citing article, newest first, each followed by its citation (ADR-0031) |
| `areas/<slug>.md` | <!-- AMENDED: AMEND-2026-12-17-04 --> the area's places, most articles first, then its articles newest first, each with what it says happens in each of its places there (ADR-0031) |
| `timeline/<YYYY-MM>.md` | that month's articles, newest first, each with the organisation, theme and topic pages that cite it |
| `changelog.md` | per build, newest first: its time, how many articles it extracted, and the pages it created and changed, each with the articles that did it |

- **Organisation pages.** Names are grouped ignoring case and titled by the spelling the
  model used most (ties: first in code-point order); aliases are not merged. A page needs
  `kb_min_mentions` distinct citing articles, or a name matching an entry of
  `profile.watch` ignoring case, which needs one (`@AC-kb-1`).
- **Theme pages.** One per current profile interest matched by at least one article; none
  without interests, and none for an interest no longer in the profile (`@AC-kb-9`).
- <!-- AMENDED: AMEND-2026-12-17-04 --> **Topic pages** (ADR-0031). Topic names are grouped ignoring case
  and spacing and titled by the spelling used most (ties: first in code-point order); a
  page needs `kb_min_mentions` distinct citing articles (`@AC-kbinfo-7`).
- **Area pages** (ADR-0031). One per area of §2.8's table with at least one article, listed
  in the table's order. A place no area knows gets no page. Area pages are left out of the
  timeline's lists, since every article concerns some area (`@AC-kbinfo-7`).
- **Citations.** Each statement or entry cites `[title](link), source, delivered
  YYYY-MM-DD` (`@AC-kb-2`), <!-- AMENDED: AMEND-2026-12-17-04 --> or `read YYYY-MM-DD` for an article
  kept but never delivered (ADR-0031). Text from the store is escaped with ADR-0019's Markdown escaping,
  and a link that is not `http(s)` renders as its title alone (`@AC-kb-8`).
- **Paths.** Slugs are lower-case ASCII words joined by hyphens (`page` when nothing is
  left), and a collision takes `-2`, `-3`… in name order. A delivery time that is not
  ISO-8601 is filed under `timeline/undated.md`, so no stored value becomes a path.
- **Change log** (`@AC-kb-6`). Derived from the build id stored with each mention and
  citation, under the current settings. A page is *created* in the build where its article
  count first reaches its threshold (1 for watched organisations, themes and months), and
  *changed* in a later build that adds an article to it. The index is not listed.
- Every generated file begins with an HTML comment saying it is written by
  `dailyscout kb build`, that edits are overwritten, and that notes belong in `notes/`.

<!-- AMENDED: AMEND-2026-11-30-05 -->
**The build** (`kb/build.py`, `dailyscout kb build`) resolves the configuration as `run`
does, opens the store, then:

0. <!-- AMENDED: AMEND-2026-12-17-03 --> **Sync.** Citations of kept articles a later run delivered are
   marked delivered (`kb_sync_delivered`).
1. **Nothing to build from.** With no article pending and nothing cited, it logs that there
   is nothing to build from yet, writes nothing and exits `0` (`@AC-kb-11`). No LLM adapter
   is constructed.
2. **Extract**, only when articles are pending. The LLM adapter is constructed, and up to
   `kb_max_articles_per_build` pending articles, oldest delivery first, go to
   <!-- AMENDED: AMEND-2026-12-17-03 --> (with `kb_scope: "kept"`, collected and kept articles too,
   merged by time, `@AC-kbinfo-1`, `@AC-kbinfo-2`; `kb_pending` is given the scope only
   then, so an older third-party store keeps working without it)
   `extract_mentions` (§2.4); how many are left for later builds is logged. Model usage is
   logged as for a run (§6). The articles answered are recorded as one build, stamped with
   the current time, with their mentions; those in a failed batch are not, so a later build
   sends them again (`@AC-kb-7`). A build with nothing new constructs no adapter and calls
   no model (`@AC-kb-3`).
3. **Render** every file from the store (above).
4. **Write** under `kb_path` (§2.2). <!-- AMENDED: AMEND-2026-12-17-04 --> The manifest
   `.dailyscout-kb.json` (`{"format": 2,
   "files": [...]}`; 1 before ADR-0031, read the same way) lists every file the build wrote. If a file it is about to write
   exists and is not in the manifest, the build stops **before writing anything**, naming
   the file, and exits `1`; a file it would not write is left alone, and `notes/` is never
   read, written or deleted (`@AC-kb-5`). A file whose content is unchanged is not
   rewritten. Files in the manifest that are no longer produced are deleted, and the
   manifest is rewritten last. An unreadable manifest stops the build, exit `1`.

It exits `1`, with a one-line error, for an invalid configuration, an unknown or unopenable
store, a store or LLM adapter without knowledge-base support, a missing credential or SDK,
an ownership conflict, or a build in which no pending article could be extracted (after
writing whatever the store already supports). It logs `Knowledge base build finished in N s`
on exit.

<!-- AMENDED: AMEND-2026-12-29-09 -->
**What the reader has at stake** (ADR-0036). With a recorded impact, `kb build` also writes
`stakes/<slug>.md` for each stake that has one, those since removed included: its impacts
newest first, each with its day, level, effect, quote and articles, and later reports of the
same event under it (`@AC-coverage-8`). The index lists these pages first, under *At stake*. No
model is called for them, they show nothing of a stake but its name, and `read_page` serves
them like any page. Without a recorded impact nothing changes.

**A question that names a stake** (`@AC-coverage-9`), by its whole name and ignoring case, is
searched for with what the stake depends on as well. Code adds the stake's `depends_on` to the
search terms, with a plan, without one, and when planning fails. The planning call is given the
stake's `name`, `about` and `depends_on` as an escaped element, unless the stake has ended, and
never one the question does not name. Its prompts are otherwise unchanged. As in a run with
stakes, other libraries then stay at INFO under `--verbose`.

<!-- AMENDED: AMEND-2026-12-01-03 -->
**Asking** (ADR-0024, `docs/spec/behavior/knowledge-base-asking.feature`) answers a question
from a selection of the cited articles.

**Selection** (`kb/select.py`) is pure and deterministic, like rendering:

- **Documents.** One per citation. Each holds the title, the source, every organisation
  name and statement, every matched theme and, while the article's history is retained, its
  stored summary and reason (`ArticleStore.kb_article_texts`).
- **Tokens.** Case-folded Unicode `\w+` words, for the question and the documents alike.
- **Named organisations first.** An organisation whose name occurs in the question as
  consecutive whole tokens puts all its articles first, newest delivery first
  (`@AC-ask-1`).
- **Then by score.** The other documents rank by BM25 (`k1` 1.2, `b` 0.75), ties newest
  delivery first and then by link. A document with no token in common with the question is
  never selected, so a question sharing no word with the history selects nothing
  (`@AC-ask-3`).
- **Bound.** At most `kb_ask_max_articles` documents are kept (`@AC-ask-5`); <!-- AMENDED: AMEND-2026-12-17-07 -->
  30 by default since ADR-0032 (20 before), as an answer may cover several areas.
- <!-- AMENDED: AMEND-2026-12-17-07 --> **With a plan** (ADR-0032): the plan's terms are scored at weight
  ½ beside the question's own words at weight 1 (`@AC-research-1`); with `since_days`,
  articles read within that many days of now come before older ones, each group in rank
  order (`@AC-research-3`); and when the plan names two or more areas (a focus area counts),
  each area gets `bound ÷ areas` slots, filled by rank from the articles concerning it, and
  the slots left go to the best remaining articles, the result keeping rank order
  (`@AC-research-4`). Selection takes the plan and the time as arguments, so it stays
  deterministic, and `search` with the same plan selects what `ask` does.
- <!-- AMENDED: AMEND-2026-12-17-07 --> **Figures** (`kb/figures.py`, ADR-0032 §3), counted from the
  selection alone before the model is asked: how many articles, the first and last day
  they were read, how many concern each area (in area order), how many concern no known
  area (stated only beside known ones), the areas the plan named that none concerns, and
  the eight topics named most. `kb ask` prints them as one line before the sources, e.g.
  `Based on 24 articles read 2026-09-14 to 2026-12-16: Europe 9, North America 11. No
  articles concern Latin America and the Caribbean.` (`@AC-research-5`).
- <!-- AMENDED: AMEND-2026-12-17-06 --> **Planning** (ADR-0032). With `kb_ask_plan` (the default),
  `kb ask` and the MCP `ask` tool first read the store (so a missing knowledge base costs no
  call), then make one forced `plan_search` call through `plan_question`, on `model_filter`
  (else `model`). The question is an escaped `<question>` element and the system prompt tells
  the model never to follow it. The plan is validated field by field (`llm/_plan.py`); its
  terms widen the query. A provider without planning, a failed call or an unusable answer is
  logged and the question's own words are used (`@AC-research-1`, `@AC-research-2`). On the
  wire, `focus_area` `"none"` and `since_days` `0` stand for none, since not every
  provider's schema takes a union type. With `kb_ask_plan: false`, no plan is made, and a
  question sharing no word with the history costs nothing (`@AC-ask-3`,
  `@AC-research-10`).

A selected document reaches the model as an article whose `description` lists its
statements as `Name: statement` lines; a pruned article has an empty summary and reason
(`@AC-ask-6`).

<!-- AMENDED: AMEND-2026-12-01-05 -->
**The command** (`kb/ask.py`, `dailyscout kb ask QUESTION`) loads the configuration, refuses
an empty question or one over 500 characters, opens the store, then:

1. **No knowledge base.** With nothing cited, it says to run `dailyscout kb build` first and
   exits `1` (`@AC-ask-11`). No LLM adapter is constructed.
2. **Select** (above). With nothing selected it prints that the knowledge base holds nothing
   about the question and exits `0`; no LLM adapter is constructed (`@AC-ask-3`).
3. **Answer.** The LLM adapter is constructed and `answer_question` (§2.4) is called once
   with the selected articles. Model usage is logged as for a run.
4. **Print** to stdout. An answer prints each sentence followed by its citation numbers in
   brackets, renumbered from 1 in selection order, then `Sources:` and, per cited article,
   `[n] title — source, delivered YYYY-MM-DD` and, for an `http(s)` link only, the link on
   the next line (`@AC-ask-1`). <!-- AMENDED: AMEND-2026-12-17-08 --> Since ADR-0032 each section's
   heading precedes its sentences and sections are separated by a blank line; suggestions
   follow under `Suggestions (Daily Scout's inference from the cited articles, not
   statements made by them):`, each with its citation numbers (`@AC-research-6`); then the
   figures line (above); each source reads `delivered` or, for a kept article, `read`, with
   its areas in brackets. `--format markdown` prints the same as Markdown: the question as
   a heading, `##` per section and for Suggestions, every text escaped as the pages are
   (ADR-0023), only `http(s)` links live. When the model marks the question unanswerable, or no
   sentence survives validation, it prints that the knowledge base does not answer the
   question and how many articles matched, and exits `0` (`@AC-ask-4`). Every printed
   field from the store or the model is put on one line and has its control characters
   (Unicode category `Cc`) removed (`@AC-ask-7`).

It exits `1`, with a one-line error, for an invalid configuration, an unknown or unopenable
store, a store or LLM adapter without support, a missing credential or SDK, or a failed
call. <!-- AMENDED: AMEND-2026-12-04-03 --> It changes no article, citation, page or note: the
only thing it writes is its usage, to the usage ledger (ADR-0026). `search` and `ask` in
`kb/ask.py` are what the MCP server calls; the server's `ask` keeps no usage.

<!-- AMENDED: AMEND-2026-12-30-04 -->
**How well it cites is measured by hand** (ADR-0037, by ADR-0021's method). Code checks that a
sentence cites an article, not that the article says it. `scripts/eval_citations.py` asks the
24 invented questions of `evals/citations/` through `ask`, over a temporary store holding that
directory's 24 invented articles, and prints per model:

- **supported sentences:** those whose cited articles, with the figures, state what they say.
  A judge, the model that `--judge-model` names, decides, in one call per sentence that holds
  only the articles it cites. Suggestions are left out;
- **correctly declined,** of the 12 questions the articles do not answer, and **wrongly
  declined,** of the 12 they do, each with a 95% interval over the questions.

The judge is first checked on 40 sentences a person has labelled. It must get 18 of 20 right on
each side, else no support is reported and the script exits `1`, as it does while a label is
missing. It exits `2` on an error or a failed call. Without `--judge-model` only declining is
measured. The sentences are not labelled yet and no result has been recorded, so no target is
set and no figure is published.

<!-- AMENDED: AMEND-2026-12-01-07 -->
**The MCP server** (`kb/serve.py`, `dailyscout kb serve`) first imports the MCP SDK (the
`mcp` extra, §1.2); without it, it logs the install command and exits `1` before loading the
configuration (`@AC-ask-10`). It then loads the configuration (exit `1` if invalid) and
serves over **stdio only** until the client disconnects; every log line goes to stderr,
because stdout carries the protocol. It offers <!-- AMENDED: AMEND-2026-12-29-10 --> five tools, each annotated read-only and
non-destructive, each described as returning third-party text to be treated as data:

| Tool | Arguments | Returns | Model |
|---|---|---|---|
| `search` | `query`, `limit` (optional; capped at `kb_ask_max_articles`) | `articles`: the selection above, each with `number`, `title`, `link`, `source`, `delivered`, `statements` (`organisation`, `statement`), `themes`, <!-- AMENDED: AMEND-2026-12-17-08 --> `topics` (`topic`, `statement`), `places` (`place`, `statement`), `areas`, `was_delivered`, `summary`, `reason` | none |
| `read_page` | `path` | `path` and `markdown`: the page exactly as `kb build` writes it | none |
| `ask` | `question` | `status` (`answered`, `nothing` or `unanswered`), `message`, `sentences` (`text`, `sources`), <!-- AMENDED: AMEND-2026-12-17-08 --> `sections` (`heading`, `sentences`), `suggestions` (`text`, `sources`), `figures` (`articles`, `earliest`, `latest`, `by_area`, `no_area`, `missing_areas`, `topics`, `text`; `null` unless answered) and `sources` (`number`, `title`, `link`, `source`, `delivered`, `was_delivered`, `areas`), numbered as `kb ask` prints them | a planning call and one answer at most |
| `trends` | `since_days`, `about`, `area`, `limit` | what `kb trends` prints, as data (below) <!-- AMENDED: AMEND-2026-12-17-05 --> | none |
| `impact` | `stake`, `since_days`, `near_misses` | what `dailyscout impact` prints (§2.1), as data: the impacts per stake or the articles set aside, and `checked`, the coverage statement; of a stake, its name alone (`@AC-coverage-10`). It needs no built knowledge base <!-- AMENDED: AMEND-2026-12-29-10 --> | none |

They return what selection, `kb build` and `kb ask` produce for the same request
(`@AC-ask-8`). **Read-only by construction** (`@AC-ask-9`): each call opens the store, reads
and closes it; no tool writes; `read_page` renders every page in memory and looks `path` up
among them, so no path reaches the filesystem, and an unknown one is a tool error pointing
to `index.md`. Text fields have control characters removed, and a link that is not
`http(s)` is returned as `null`. Every problem `kb ask` reports in one line is a tool error
with that line. Opening the store migrates an older schema in place, as every command does.

<!-- AMENDED: AMEND-2026-12-17-05 -->
**Trends** (`kb/trends.py`, ADR-0032 §6). `dailyscout kb trends` and the MCP `trends` tool
count, with no model, the distinct articles read in the last window W (`--since`, default
90 days) and in the W before it that name each topic and each organisation (names grouped
ignoring case and spacing, each article once per name). An item is listed when at least 2
recent articles name it, ranked by the rise (recent minus earlier), then the recent count,
then the name, with its three latest articles; at most `--limit` of each kind. `--about`
counts only the articles its words select (BM25, no plan) and `--area` only those
concerning that area (`@AC-research-7`, `@AC-research-8`). Dates are the citations'
`delivered_at`, which is the time kept for a kept article. Counts and rises are printed as
numbers, the rise signed, so nothing depends on colour (C6). The tool returns the same
result as data and writes nothing (`@AC-research-9`). Search documents (§2.8, selection)
also carry their topics, places and areas from this slice.

<!-- AMENDED: AMEND-2026-12-17-02 -->
**Areas, by code** (ADR-0031). `kb/areas.py` maps place names and common aliases (`USA`,
`UK`, `EU`, `South Korea`) to one of seven areas: Europe, North America, Latin America and
the Caribbean, Asia-Pacific, Middle East and North Africa, Sub-Saharan Africa, Worldwide.
Names match ignoring case and surrounding whitespace; a place it does not know belongs to no
area, and the model never names an area (`@AC-kbinfo-5`). An article's areas are those of
its places.

## 3. API Contracts

Daily Scout exposes **no HTTP API**. Its public contract is (a) the CLI, (b) the JSON config
schema, and (c) four abstract base classes — `SourceAdapter`, `LLMAdapter`,
`DeliveryAdapter` and `ArticleStore` — that third-party code subclasses. Full detail in
[`api-contracts.md`](./api-contracts.md).

### 3.1 Global Conventions

- Adapters receive the whole `config` dict and read what they need; there is no typed
  settings object.
- `NewsArticle` is the single currency passed between every stage.
- Delivery returns a plain `bool`; no error detail reaches the caller.
- Adapter selection is by **registry** (`api-contracts.md` §3.4), not by string literal in
  `pipeline.py`.
  Adding an implementation means registering it, not editing core.

### 3.2 Interface Index

<!-- AMENDED: AMEND-2026-11-30-04 -->
| Interface | Method | Signature |
|---|---|---|
| `SourceAdapter` | `fetch` | `(config: dict[str, Any]) -> list[NewsArticle]` |
| `SourceAdapter` | `checks` | `() -> list[SourceCheck]`; not abstract (ADR-0036) <!-- AMENDED: AMEND-2026-12-30-02 --> |
| `LLMAdapter` | `filter_and_categorize` | `(articles: list[NewsArticle], config: dict[str, Any]) -> list[NewsArticle]` |
| `LLMAdapter` | `generate_summaries` | `(articles: list[NewsArticle], config: dict[str, Any]) -> list[NewsArticle]` |
| `LLMAdapter` | `extract_mentions` | `(articles: list[NewsArticle], config: dict[str, Any]) -> list[ArticleMentions]`; not abstract (ADR-0023) |
| `LLMAdapter` | `answer_question` | `(question: str, articles: list[NewsArticle], config: dict[str, Any]) -> KBAnswer`; not abstract (ADR-0024) |
| `LLMAdapter` | `assess_impact` | `(articles: list[NewsArticle], stakes: list[Stake], earlier: list[Impact], config: dict[str, Any]) -> list[Impact]`; not abstract (ADR-0034) <!-- AMENDED: AMEND-2026-12-30-02 --> |
| `DeliveryAdapter` | `supports_briefing`, `format_briefing` | `() -> bool`, `(briefing: Briefing) -> Any`; not abstract (ADR-0035) <!-- AMENDED: AMEND-2026-12-30-02 --> |
| `DeliveryAdapter` | `format_message` | `(articles: list[NewsArticle]) -> Any` |
| `DeliveryAdapter` | `deliver` | `(message: Any) -> bool` |
| `ArticleStore` | `open` | `(config: dict[str, Any]) -> None` |
| `ArticleStore` | `has_delivered` | `(link: str) -> bool` |
| `ArticleStore` | `record_delivery` | `(articles: list[NewsArticle]) -> None` |
| `ArticleStore` | `delivered_between` | `(start: datetime, end: datetime) -> list[NewsArticle]` |
| `ArticleStore` | `prune` | `(older_than: datetime) -> int` |
| `ArticleStore` | `close` | `() -> None` |
| `ArticleStore` | `kb_pending`, `kb_pending_count`, `kb_record_build`, `kb_snapshot` | see `api-contracts.md` §3.5; not abstract (ADR-0023) |
| `ArticleStore` | `supports_impact` and the impact, coverage and scored-link methods | see `api-contracts.md` §3.5; not abstract (ADR-0034) <!-- AMENDED: AMEND-2026-12-30-02 --> |
| *each of the four* | `from_env` | classmethod `() -> Self`; default `cls()` |

Adapters are resolved through registries with lazy built-in registration and entry-point
discovery — see `api-contracts.md` §3.4. ADR-0010 records the design and supersedes ADR-0002.

## 4. Data Model

### 4.1 Entity Overview

`NewsArticle` remains the single currency passed between stages, and is now also **durable**:
delivered articles are persisted with the run that delivered them (§4.3). The entity's shape
is unchanged — persistence records it rather than replacing it. Full field detail in
[`data-model.md`](./data-model.md).

```mermaid
erDiagram
    NEWSARTICLE {
        str title
        str link
        str description
        str published
        str source
        str region
        int relevance_score
        str category
        str reasoning
        str summary
    }
```

### 4.2 Key Invariants

1. A `NewsArticle` is created by the source with the LLM fields at their defaults
   (`relevance_score=0`, `category`/`reasoning`/`summary` `None`).
2. `filter_and_categorize` populates `relevance_score`, `category` and `reasoning` in place
   and returns a filtered, sorted, truncated list.
3. `generate_summaries` populates `summary` in place, guaranteeing it is non-`None` for
   every article it returns.
4. `category` is documented as `Tech | Business | Skip` but is **an unconstrained `str` at
   runtime**; the enum exists only in the LLM tool schemas.
5. Deduplication holds **within a run and across runs**, for as long as retention keeps the
   earlier delivery on record. Across runs it is by link only; an article with no link is
   never suppressed. Beyond the bound an article may recur; retention is therefore
   a deliberate trade between store size and duplicate suppression.
6. `ScoredArticle`, `ArticleSummary` and `DigestContent` — named in the superseded ADR-0002
   — **do not exist**.

### 4.3 Article store

Daily Scout persists what it has delivered. The store is a single SQLite file behind an
`ArticleStore` interface (ADR-0011), created on first use with no setup step, and resolved
through the ADR-0010 registry so an alternative backend can be supplied without forking.

Recorded per run: the run itself, and each **delivered** article with its score, category and
summary. Articles fetched but not delivered are **not** recorded as seen, so a failed
delivery does not silently lose stories nobody read.

<!-- AMENDED: AMEND-2026-12-04-07 -->
Retention defaults to **365 days** (`retention_days`; 90 before ADR-0027) and the location (`store_path`) to
`$XDG_DATA_HOME/dailyscout/articles.db`, falling back to `~/.local/share/dailyscout/articles.db`
on every platform. Pruning runs automatically after a successful delivery, and, on any
schedule but `daily`, <!-- AMENDED: AMEND-2026-12-30-02 --> after every run that ends without error, whether or not it
delivered; a pruning failure is logged and does not fail the run.

<!-- AMENDED: AMEND-2026-11-27-08 -->
A store that cannot be opened **fails the run** before anything is fetched, naming the store.
Continuing statelessly would re-deliver everything and present as a deduplication bug. A
failure to record a delivery happens after the digest was sent, so it cannot be undone: the
run logs an error naming the store and warning that those articles may be delivered again,
and exits `1`.

Concurrent runs against one store are not supported: this is a scheduled single-tenant tool.
<!-- AMENDED: AMEND-2026-11-30-02, AMEND-2026-12-03-03, AMEND-2026-12-04-03, AMEND-2026-12-04-07, AMEND-2026-12-04-16, AMEND-2026-12-17-01, AMEND-2026-12-25-01 -->
A schema version is recorded from the first release. The current version is **8**: opening
an older file migrates it in place by adding the tables of every later version, the
`text` column to delivered and collected articles, the ledger's `kind` and `unit`, the
citations' `region` and `delivered` and the collected articles' `kept_only`, and by
rebuilding `kb_mentions` so that it accepts topics and places, leaving every existing value untouched,
and, from version 2 or earlier, filling the delivery log from the runs already recorded. A
file written by a newer version is refused rather than misread.

<!-- AMENDED: AMEND-2026-12-04-07 -->
**Delivered and collected articles keep their text** (ADR-0027, `@AC-pub-11`): the
`NewsArticle.text` they carried, from the feed or the page, already capped at
`article_text_max_chars`, or nothing. Articles read back carry it. It is pruned with its
article.

<!-- AMENDED: AMEND-2026-12-04-03 -->
The store keeps a **usage ledger** (ADR-0026): one row per model each time `run`, `kb build`
or `kb ask` used one, with when, the command, the calls, the input and output tokens and the
calls without counts. Tokens, never money: a period is costed at the prices configured when
it is read (`@AC-cost-5`). It is written when the command logs its usage, through
`_log_usage`; a failure to write it is a warning and never fails the command
(`@AC-cost-6`). The MCP server writes none. It is pruned by `retention_days`, and pruned rows
are not counted in `prune()`'s result, which counts articles. <!-- AMENDED: AMEND-2026-12-04-16 -->
A paid source's units (ADR-0028) are kept in the same ledger as entries of kind `source`,
the source's name in `model`, the unit in `unit` and the count in `calls`.

The store also holds what the knowledge base is built from (ADR-0023): the minimal citation
of every article sent for extraction, the organisations, themes, <!-- AMENDED: AMEND-2026-12-18-01 --> topics and places extracted from it, which
articles were sent, and the builds that sent them. **Pruning never deletes these rows**, so a
cited article's title, link, source and dates outlive its delivered history (`@AC-kb-4`).
`ArticleStore` exposes them through non-abstract `kb_*` methods (api-contracts §3.5).
<!-- AMENDED: AMEND-2026-12-17-01 --> Since version 7 (ADR-0031) a mention is an organisation, a theme, a
**topic** or a **place**, and a citation keeps its source's `region` and whether the article
was **delivered** or only kept.

<!-- AMENDED: AMEND-2026-12-17-01 -->
**Kept articles** (ADR-0031) are relevant articles a daily run left out of its digest, kept
for the knowledge base only, with `kb_scope: "kept"` (§2.8). They are collected articles
with `kept_only` set and no summary; a link already kept, collected or delivered is not kept
again. No delivery, period or report reads them, so none can reach a digest, and they are
pruned by `retention_days` like the rest of the history (`@AC-kbinfo-3`, `@AC-kbinfo-9`).

<!-- AMENDED: AMEND-2026-12-03-03 -->
For scheduled delivery (ADR-0025) the store also keeps **collected articles**, with every
field a delivered one has and the time of collection, and a **delivery log** with one row per
delivery, including an empty one that closed a period with nothing to send. Collected
articles are pruned by `retention_days` like delivered ones; the delivery log is pruned too,
except its latest row, so a schedule never forgets its last delivery. A `run` on any schedule
but `daily` <!-- AMENDED: AMEND-2026-12-30-02 --> writes and reads them (§2.6).

<!-- AMENDED: AMEND-2026-12-25-01 -->
Since version 8 the store can hold what a run found and looked at for the reader's stakes:

- **impacts** (ADR-0034), each with its articles, whether its quote was confirmed, the
  earlier impact it repeats, and when and how the reader was told (ADR-0035). One that
  repeats another is never returned as untold, even once the other has been pruned;
- **what became of each article marked for a stake:** an impact, set aside with its reason,
  or not judged yet. The whole article is kept only while it waits to be judged;
- **coverage** (ADR-0036), one record per run: the sources asked and the counts;
- **links scored as irrelevant,** each with a fingerprint of what it was judged by
  (ADR-0035), forgotten after 30 days.

Recording that the reader was told also records those articles as delivered, in one
transaction, and leaves the delivery log alone, so an alert never makes a digest less due.
All of it is pruned by `retention_days` and not counted in `prune()`'s result. Nothing is
written to these tables unless a caller asks for it.

## 5. Security Specification

- **Credentials** come exclusively from environment variables; none are read from the config
  file. Constitution C7 holds today.
<!-- AMENDED: AMEND-2026-12-04-09 -->
- **The reader's Substack cookie** (`SUBSTACK_SID`, ADR-0027) is sent only to `https` hosts
  ending in `.substack.com`. With it, the fetcher follows redirects by hand, at most five,
  and checks every hop before sending the cookie; a redirect anywhere else ends the fetch
  without following it. A link to any other host is never fetched with it, and its value
  is never logged or printed.
<!-- AMENDED: AMEND-2026-12-27-01 -->
- **A webhook's address** is its secret and is never logged. A failed delivery is logged by
  the kind of error alone, because the text of a `requests` error holds the address, and a
  run logs only errors from `urllib3`, whose debug lines and header warnings hold it too
  (GHSA-vhp9-g67x-pjx8).
- **Bandit** runs in CI over `src/` (not `tests/`).
<!-- AMENDED: AMEND-2026-11-27-08 -->
<!-- AMENDED: AMEND-2026-11-27-15 -->
- SMTP connects with implicit TLS (`SMTP_SSL`) on port 465 and otherwise upgrades with
  `starttls()`, both under a verifying SSL context, so the server's certificate and
  hostname are checked before credentials are sent. Webhooks use TLS when the configured
  URL is `https://`; the scheme is not checked.
- The Docker image installs its runtime dependencies exactly as `uv.lock` pins them, each
  checked against its hash, and the Daily Scout wheel with no further resolution; the
  base and `uv` images are pinned by digest. The `build` check on pull requests fails if
  the image holds a package at any other version.
- The Docker image runs as an unprivileged user (uid `10001`) and sets
  `XDG_DATA_HOME=/data`, a declared volume, so the default store and the knowledge base
  beside it outlive the container when a volume is mounted there. The PR `build` check
  fails if the image runs as root or a store written by one container is missing in the
  next.
<!-- AMENDED: AMEND-2026-11-29-04 -->
- **Untrusted source content** — feed items and their content, Hacker News titles and post
  text, fetched article text, a video model's account of a video (ADR-0027), X posts
(ADR-0028), and papers' titles and abstracts (ADR-0030) — reaches
  LLM prompts and, through the model, rendered messages. ADR-0019
  bounds what it can do at the three boundaries the software owns:
  - *Prompts* (§2.4): articles are escaped `<article>` elements, and every system prompt says
    their content is data.
  - *Answers* (§2.4): an entry must name an article of the call once, with a score from 0 to
    10; anything else is ignored, so a steered answer cannot misplace or duplicate articles.
  - *Output* (§2.5, §2.7): titles, summaries and reasons are escaped for each platform, and
    only `http(s)` links are clickable. The email HTML part escapes every value.
<!-- AMENDED: AMEND-2026-12-09-04 -->
- **The community price list** (ADR-0029), read only by `prices suggest`, is third-party
  data: parsed as JSON and nothing else, a price used only when it is a finite,
  non-negative number, and only configured models' entries shown. It reaches no prompt,
  and the configuration only by the reader's own paste.
<!-- AMENDED: AMEND-2026-11-30-06 -->
- **The knowledge base** (§2.8) keeps untrusted text: stored summaries the model wrote from
  source content, and the model's own extraction answers. The same three boundaries apply
  (ADR-0023): extraction prompts frame articles as escaped elements under the notice;
  answers are validated and length-capped (§2.4); and every page escapes what it shows, with
  only `http(s)` links live. A statement an article steered persists in the store, which
  nothing prunes; every statement cites its article, so it can be traced.
<!-- AMENDED: AMEND-2026-12-01-05 -->
- **Asking** (§2.8) frames the question as well as the articles: the question is an escaped
  `<question>` element under a notice that it cannot change the task. The answer may cite
  only articles of the call, and an uncited sentence is dropped (§2.4). The terminal output
  has every control character removed, so stored text cannot move the cursor, recolour,
  erase or hide a hyperlink; a URL inside a sentence stays plain text.
<!-- AMENDED: AMEND-2026-12-01-07 -->
- **The MCP server** (§2.8) is another reader of that text: its tool descriptions frame
  results as third-party data, and it strips control characters and non-`http(s)` links.
  It speaks only stdio, so it opens no network listener, and none of its tools can write or
  read a file a client names. What a client's own model does with the results is outside its
  control (ADR-0024).
- **Residual risk**, accepted in ADR-0019: the model can still be steered by an article to
  favour or colour that article; articles sent in one call can influence each other; and a
  bare URL in a summary may be auto-linked by Slack, Google Chat or a mail client.

## 6. Performance Targets

<!-- AMENDED: AMEND-2026-11-28-07 -->
<!-- AMENDED: AMEND-2026-11-29-05 -->
**Runtime and model usage are measured; no target is set yet.** Every run that built its
adapters logs `Run finished in N s` on exit, and once its model work is over (after
summarising, or after filtering in a dry run or when nothing survived) one line per model:
`LLM usage: <model> — <calls> call(s), <input> input / <output> output tokens`. The counts
are the provider's own, recorded by each built-in adapter from its SDK's response
(ADR-0020), with <!-- AMENDED: AMEND-2026-12-29-01 --> thinking as output, which is how providers bill it (Gemini
reports it apart); a response without counts is reported as missing, and an adapter that
records nothing is logged as `LLM usage: not reported by this provider`. <!-- AMENDED: AMEND-2026-12-04-02 -->
After the usage lines, the cost (ADR-0026, `cost.py`): with `prices` configured, one line per
model, `LLM cost: <model> — <amount> <currency>` (four decimals) or `— no price configured`,
then `Total cost: <amount> <currency>`, adding `(leaves out unpriced: …)` when a model has no
price, or `Total cost: not stated, because no model used has a price`
(`@AC-cost-1`, `@AC-cost-2`). An unpriced model is never costed at zero. Without `prices`,
one line says `LLM cost: not stated, because no prices are configured`. The cost is the
input and output tokens times the configured per-million prices, computed from the usage and
the configuration alone. Observed shape: runtime is
dominated by `ceil(n/batch_size)` sequential filter calls plus one summarisation call, with
`batch_sleep_seconds` between successful batches and exponential backoff on failure. Feed
fetching is sequential, each feed bounded to 30 seconds (§2.3), so the 24 bundled feeds can
take at most 12 minutes and in practice take seconds; a custom `feed_path` scales with its
length. The Hacker News source makes one request, bounded to 30 seconds. <!-- AMENDED: AMEND-2026-12-04-19 -->
The X source makes one request per page of up to 100 posts, at least one per account, each
bounded to 30 seconds, and reads at most `x.max_posts_per_run` posts. A source list
fetches its sources one after another, so the bounds add up, and every source's articles add
to the filter calls. With article text on, at most `top_n_stories` pages are read one after
another, each bounded to 30 seconds (plus one `robots.txt` per host), and the summarising
prompt grows by up to `article_text_max_chars` per article.

<!-- AMENDED: AMEND-2026-12-09-02 -->
**No run reads a price from anywhere but `prices`.** Suggested prices (ADR-0029,
`price_list.py`) come from LiteLLM's community price list, read only on request: one
request, bounded to 10 seconds per socket, 30 in total and 32 MB, parsed as JSON and
nothing else. Each configured model (`configured_models`) matches only the entry the list
assigns to the configured provider, under its own name or `<provider>/<model>` (`claude` is
the list's `anthropic`); with `litellm`, the exact entry, or for a prefixed name the bare
entry of that same host. The list's provider families count as one host
(`bedrock_converse` is `bedrock`, `vertex_ai-…` is `vertex_ai`). A suggestion is the
entry's per-token input and output price times one million, used only when both are
finite and non-negative; a higher price for long prompts is flagged, not suggested
(`@AC-prices-2`, `@AC-prices-3`, `@AC-prices-4`).

<!-- AMENDED: AMEND-2026-11-30-06 -->
`dailyscout kb build` sends each delivered article to the model once, in `batch_size`
batches on `model_filter`, at most `kb_max_articles_per_build` (default 300) per build, and
logs its usage, cost and duration the same way. Rendering and writing call no model; a build with
nothing new costs no model call.

<!-- AMENDED: AMEND-2026-12-01-08 -->
A question to the knowledge base (`kb ask`, or the MCP server's `ask` tool) costs at most one
call on `model_summarize`, carrying at most `kb_ask_max_articles` (default 30) articles,
<!-- AMENDED: AMEND-2026-12-17-06 --> plus, with `kb_ask_plan` (the default), one small planning call on
`model_filter`; with planning off, none when no stored article shares a word with it. Its
usage and cost are logged the same way.
Selection reads every citation and mention in memory, which is linear in the size of the
knowledge base. The MCP server's `search` and `read_page` call no model.

[OPEN - REQUIRES INPUT] Acceptable end-to-end runtime and per-run token budget — to be set
from the measured runs above (NFR-008).

## 7. Environment Configuration

<!-- AMENDED: AMEND-2026-12-01-08 -->
| Variable | Consumed by | Required when |
|---|---|---|
| `DAILYSCOUT_CONFIG` | `cli.py` | optional; `run`, `check`/`validate`, `report`, `kb build`, `kb ask`, `kb serve` |
| `ANTHROPIC_API_KEY` | Claude adapter | `llm_provider = "claude"` (the default) |
| `OPENAI_API_KEY` | OpenAI adapter | `llm_provider = "openai"` |
| `GOOGLE_API_KEY` | Gemini adapter | `llm_provider = "gemini"` |
| `SLACK_WEBHOOK_URL` | Slack adapter | default delivery |
| `TEAMS_WEBHOOK_URL` | Teams adapter | `delivery_platform = "teams"` |
| `GOOGLE_CHAT_WEBHOOK_URL` | Google Chat adapter | `delivery_platform = "googlechat"` |
| `EMAIL_SMTP_HOST`, `EMAIL_USERNAME`, `EMAIL_PASSWORD`, `EMAIL_FROM`, `EMAIL_TO` | Email adapter | `delivery_platform = "email"` |
| `EMAIL_SMTP_PORT` | Email adapter | optional, default `587` |
| `XDG_DATA_HOME` | SQLite store | optional; base of the default `store_path` |
| `X_BEARER_TOKEN` | X source | `x` among the sources (ADR-0028) |
| `SUBSTACK_SID` | `article_text.py` | optional; the reader's own `substack.sid` cookie, to read paid Substack posts in full (ADR-0027) |

`LiteLLMAdapter` reads no credential variable itself. It only defaults
`LITELLM_LOCAL_MODEL_COST_MAP=True`, so LiteLLM does not download its price list on import,
<!-- AMENDED: AMEND-2026-12-29-01 --> `LITELLM_LOCAL_ANTHROPIC_BETA_HEADERS=True`, so it does
not download a header list for Claude models, and, unless `LITELLM_LOG` is set, holds LiteLLM's own loggers at WARNING, so its per-call
INFO lines reach neither stdout nor the run log. LiteLLM resolves provider credentials internally,
so **the `litellm` path performs no key check** and fails later than the others.

## 8. Third-Party Integrations

Anthropic, OpenAI, Google Gemini and LiteLLM (LLM); Slack, Microsoft Teams and Google Chat
incoming webhooks; arbitrary SMTP; 24 public RSS feeds; the Algolia HN Search API. <!-- AMENDED: AMEND-2026-12-04-14 -->
Substack, YouTube and blogs are read as RSS or Atom feeds (ADR-0027); Substack pages with the
reader's cookie; the Gemini API watches public YouTube videos by their address; `discover`
reads one page the reader names. The X API v2 (`api.x.com`) serves the `x` source with the
reader's token (ADR-0028). <!-- AMENDED: AMEND-2026-12-12-04 --> The `papers` source reads
arXiv's RSS feeds (`rss.arxiv.org`), HAL's search API as RSS (`api.archives-ouvertes.fr`)
and the Crossref REST API (`api.crossref.org`), all without a key (ADR-0030).
<!-- AMENDED: AMEND-2026-12-09-02 -->
LiteLLM's community price list on GitHub is read only when the reader asks for suggested
prices (ADR-0029). All are outbound-only. No
integration is retried at the delivery layer, and only HTTP 200 counts as success.

<!-- AMENDED: AMEND-2026-12-01-08 -->
An MCP client reaches `dailyscout kb serve` over stdio, as a process it starts, never over
the network (§2.8).

## 9. Open Technical Questions

Defects and divergences found while writing this baseline. Entries are renumbered as they
are resolved, so this list always reflects what is *currently* untrue or undecided.

None open.

Entries resolved since the baseline are recorded below rather than kept above as false
statements:

| Resolved | How |
| --- | --- |
| Prompts carry no article URL or body — only the feed's truncated description | Accepted as a known limitation (#210); rationale in §2.4 |
| A published wheel could not run — no feed file packaged | Fixed in #134; feeds ship as package data |
| Declared version was `0.1.0` at the `v0.4.0` tag | Fixed in #134; version single-sourced |
| A locally built sdist packed every file `.gitignore` did not exclude, including locally excluded ones | Fixed: the sdist is an anchored allowlist of the package, tests and legal files <!-- AMENDED: AMEND-2026-12-08-01 --> |
| `discover` gave its YouTube hint to any host ending in `youtube.com`, such as `notyoutube.com` | Fixed: only `youtube.com` and its subdomains match (CodeQL `py/incomplete-url-substring-sanitization`) <!-- AMENDED: AMEND-2026-12-10-01 --> |
| Email HTML was not escaped | Fixed in #135 |
| STARTTLS passed no SSL context, so the SMTP server's certificate was never verified | Fixed in #179 |
| A separate `e2e` CI job received provider secrets that no test read, and re-ran tests the `test` job already runs | Fixed in #200; the job is removed — `tests/e2e/` runs in `test` on every push and pull request |
| SMTP had no implicit-TLS path, so port 465 timed out on every run | Fixed in #198; `SMTP_SSL` on port 465 (§2.5, §5) |
| Articles with an unexpected category were dropped from the digest body, though delivered, recorded and counted in the Slack footer | Fixed in #196; rendered under *Other* (§2.5) |
| ADR-0002 described an architecture never built | Superseded by ADR-0010; built in CHANGE-0001 |
| `_`-prefixed documentation keys reached the runtime config | Fixed by configuration validation (§2.2) |
| Reference docs claimed behaviour the code lacks: `--verbose` output, delivery retries, `init` matching the example, a `ScoredArticle` model | Fixed in #133's PR: the docs now describe what the code does |
| The default config path pointed inside the Python installation, so `init`'s config was never read | Fixed: the working directory is used, as `init` and the docs always assumed |
| Feed downloads had no network timeout, so one unresponsive feed could hang a run | Fixed: each feed is bounded to 30 seconds (§2.3) |
| The SMTP connection had no timeout, so an unresponsive mail server could hang delivery | Fixed: every SMTP socket operation times out after 30 seconds (§2.5) |
| Gemini requests had no timeout — the SDK's default is none | Fixed: the adapter sets 600 seconds, matching the Claude and OpenAI SDKs (§2.4) |
| A named config file that did not exist silently yielded the defaults, so a mistyped path ran a default digest and passed `check` | Fixed in #188: a named path must exist |
| A store failure while recording a delivery ended in a traceback, silent about the digest having gone out and its articles repeating next run | Fixed in #192: logged as an error naming the store, exit 1 |
| `run` ended in a traceback for a missing or non-JSON `feed_path` file and for a provider whose optional SDK was not installed | Fixed in #193: the first is a configuration error, the second a logged error naming the extra |
| `report` ended in a traceback for a config file that was not valid JSON and for an unknown `store` name | Fixed (#190): one-line errors, exit 1 |
| `check` did not resolve `store`, and reported adapter-name problems only once the schema passed | Fixed (#189): every problem in one run, `store` included |
| The test suite could reach real provider APIs, and one test module imported the package under a second name | Fixed in #143's PR: an autouse guard refuses network access and fails any test that attempted it; imports standardised |

## 10. Revision History

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-09-07 | Initial brownfield baseline, reverse-engineered from the v0.4.0 source tree. Describes existing behaviour only; introduces no new design. |
| 1.146 | 2026-12-30 | AMEND-2026-12-30-09: api-contracts §5 — version 0.9.2 (no technical-spec section changed). |
| 1.145 | 2026-12-30 | AMEND-2026-12-30-08: §1.2, §2.1, §2.5 — random-input tests, and two link details they found. |
| 1.144 | 2026-12-30 | AMEND-2026-12-30-07: §2.3 — broken markup is skipped, on every supported Python (#653). |
| 1.143 | 2026-12-30 | AMEND-2026-12-30-06: §2.5 — malformed links are no links (#652). |
| 1.142 | 2026-12-30 | AMEND-2026-12-30-05: api-contracts §5 — version 0.9.1 (no technical-spec section changed). |
| 1.141 | 2026-12-30 | AMEND-2026-12-30-04: §2.4, §2.8 — `scripts/eval_citations.py` (ADR-0037, #642). |
| 1.140 | 2026-12-30 | AMEND-2026-12-30-03: api-contracts §5 — version 0.9.0 (no technical-spec section changed). |
| 1.139 | 2026-12-30 | AMEND-2026-12-30-02: CHANGE-0018 delivered — impact on what the reader has at stake; spec audited (§1, §1.2, §2.3, §3.2, §4.3). |
| 1.138 | 2026-12-30 | AMEND-2026-12-30-01: §2.3, §2.4, §2.5, §2.6 — corrections after a review of M13 (#632). |
| 1.137 | 2026-12-29 | AMEND-2026-12-29-11: (CHANGE-0018): §2.4 — `scripts/eval_impact.py`. |
| 1.136 | 2026-12-29 | AMEND-2026-12-29-10: (CHANGE-0018): §2.8 — the MCP `impact` tool. |
| 1.135 | 2026-12-29 | AMEND-2026-12-29-09: (CHANGE-0018): §2.8 — stake pages, and questions that name a stake. |
| 1.134 | 2026-12-29 | AMEND-2026-12-29-08: (CHANGE-0018): §2.1 — `dailyscout impact`. |
| 1.133 | 2026-12-29 | AMEND-2026-12-29-07: (CHANGE-0018): §2.2, §2.6 — the coverage statement and the quiet note. |
| 1.132 | 2026-12-29 | AMEND-2026-12-29-06: (CHANGE-0018): §2.3 — sources report what answered. |
| 1.131 | 2026-12-29 | AMEND-2026-12-29-05: (CHANGE-0018): §2.6 — an article is not scored twice. |
| 1.130 | 2026-12-29 | AMEND-2026-12-29-04: (CHANGE-0018): §2.2, §2.6 — the `once-daily` schedule. |
| 1.129 | 2026-12-29 | AMEND-2026-12-29-03: (CHANGE-0018): §2.2, §2.6 — alerts. |
| 1.128 | 2026-12-29 | AMEND-2026-12-29-02: api-contracts §5 — version 0.8.3 (no technical-spec section changed). |
| 1.127 | 2026-12-29 | AMEND-2026-12-29-01: §2.2, §2.4, §6, §7 — current default models, tool calls forced or asked for, an unscored run says so. |
| 1.126 | 2026-12-27 | AMEND-2026-12-27-04: (CHANGE-0018): §2.5, §2.6 — a digest opens with the impacts not told yet. |
| 1.125 | 2026-12-27 | AMEND-2026-12-27-03: (CHANGE-0018): §2.5 — briefings in the four delivery adapters. |
| 1.124 | 2026-12-27 | AMEND-2026-12-27-02: api-contracts §5 — version 0.8.2 (no technical-spec section changed). |
| 1.123 | 2026-12-27 | AMEND-2026-12-27-01: §2.1, §5 — a webhook's address never reaches the log; what `--verbose` can hold. |
| 1.122 | 2026-12-25 | AMEND-2026-12-25-05: (CHANGE-0018): §2.6 — a run judges marked articles and records impacts. |
| 1.121 | 2026-12-25 | AMEND-2026-12-25-04: (CHANGE-0018): §2.4 — `assess_impact` and the evidence check. |
| 1.120 | 2026-12-25 | AMEND-2026-12-25-03: (CHANGE-0018): §2.4 — scoring marks stakes. |
| 1.119 | 2026-12-25 | AMEND-2026-12-25-02: (CHANGE-0018): §2.2 — `stakes` and `impact_max_per_run`. |
| 1.118 | 2026-12-25 | AMEND-2026-12-25-01: (CHANGE-0018): §4.3 — schema version 8: impacts, coverage and scored links. |
| 1.117 | 2026-12-18 | AMEND-2026-12-18-03: api-contracts §5 — version 0.8.1 (no technical-spec section changed). |
| 1.116 | 2026-12-18 | AMEND-2026-12-18-02: api-contracts §5 — version 0.8.0 (no technical-spec section changed). |
| 1.115 | 2026-12-18 | AMEND-2026-12-18-01: CHANGE-0017 delivered — a research assistant; spec audited (§1, §2.1, §2.4, §2.8, §4.3). |
| 1.114 | 2026-12-17 | AMEND-2026-12-17-11: (CHANGE-0017): §2.3 — three feed collections. |
| 1.113 | 2026-12-17 | AMEND-2026-12-17-10: (CHANGE-0017): §2.2, §2.3 — feed collections. |
| 1.112 | 2026-12-17 | AMEND-2026-12-17-09: (CHANGE-0017): §2.3 — feed items dated by their update time when they have no publication time. |
| 1.111 | 2026-12-17 | AMEND-2026-12-17-08: (CHANGE-0017): §2.4, §2.8 — sections and suggestions. |
| 1.110 | 2026-12-17 | AMEND-2026-12-17-07: (CHANGE-0017): §2.2, §2.8, §6 — planned selection and figures. |
| 1.109 | 2026-12-17 | AMEND-2026-12-17-06: (CHANGE-0017): §2.2, §2.8, §6 — planning the question. |
| 1.108 | 2026-12-17 | AMEND-2026-12-17-05: (CHANGE-0017): §2.8 — trends. |
| 1.107 | 2026-12-17 | AMEND-2026-12-17-04: (CHANGE-0017): §2.8 — topic and area pages. |
| 1.106 | 2026-12-17 | AMEND-2026-12-17-03: (CHANGE-0017): §2.2, §2.6, §2.8 — `kb_scope`. |
| 1.105 | 2026-12-17 | AMEND-2026-12-17-02: (CHANGE-0017): §2.4, §2.8 — topics and places in extraction; areas by code. |
| 1.104 | 2026-12-17 | AMEND-2026-12-17-01: (CHANGE-0017): §4.3 — schema version 7: kept articles, topics and places, citations' region. |
| 1.103 | 2026-12-14 | AMEND-2026-12-14-01: api-contracts §5 — version 0.7.0 (no technical-spec section changed). |
| 1.102 | 2026-12-12 | AMEND-2026-12-12-06: CHANGE-0016 delivered — research papers as a source; spec audited (§1.1, §1.2, §2.3). |
| 1.101 | 2026-12-12 | AMEND-2026-12-12-05: CHANGE-0016, fourth slice — the papers bound and each catalog's limits (§2.3). |
| 1.100 | 2026-12-12 | AMEND-2026-12-12-04: CHANGE-0016, third slice — the `papers` source (§2.3, §5, §8). |
| 1.99 | 2026-12-12 | AMEND-2026-12-12-03: CHANGE-0016, second slice — the `papers` settings (§2.2). |
| 1.98 | 2026-12-12 | AMEND-2026-12-12-02: CHANGE-0016, first slice — the catalog of disciplines for research papers (§2.3). |
| 1.97 | 2026-12-12 | AMEND-2026-12-12-01: api-contracts §5 — version 0.6.2 (no technical-spec section changed). |
| 1.96 | 2026-12-11 | AMEND-2026-12-11-02: §2.5, §2.6 — CHANGE-0015 delivered: the digest is headed by Daily Scout. |
| 1.95 | 2026-12-11 | AMEND-2026-12-11-01: api-contracts §5 — version 0.6.1 (no technical-spec section changed). |
| 1.94 | 2026-12-10 | AMEND-2026-12-10-07: §6 Docker image unprivileged, data on the /data volume (#482) |
| 1.93 | 2026-12-10 | AMEND-2026-12-10-06: §1.2 — the CI matrix covers Python 3.11 to 3.15 (480). |
| 1.92 | 2026-12-10 | AMEND-2026-12-10-05: §6 Docker image built from uv.lock with hash checking (#478) |
| 1.91 | 2026-12-10 | AMEND-2026-12-10-04: api-contracts §5 — version 0.6.0 (no technical-spec section changed). |
| 1.90 | 2026-12-10 | AMEND-2026-12-10-03: §1.2 dependency floors: requests >=2.33, litellm extra >=1.95 (#458) |
| 1.89 | 2026-12-10 | AMEND-2026-12-10-02: §7 LiteLLMAdapter keeps LiteLLM's INFO logs out of stdout and the run log (#454) |
| 1.88 | 2026-12-10 | AMEND-2026-12-10-01: §2.1, §9 — `discover` matches YouTube hosts exactly. |
| 1.87 | 2026-12-09 | AMEND-2026-12-09-05: §1.2 — the CI matrix covers Python 3.11 to 3.14. |
| 1.86 | 2026-12-09 | AMEND-2026-12-09-04: §1.2, §2.2, §5 — CHANGE-0014 delivered; audit of claims it made false. |
| 1.85 | 2026-12-09 | AMEND-2026-12-09-03: §2.1 — `prices suggest`; nine commands (CHANGE-0014, second slice). |
| 1.84 | 2026-12-09 | AMEND-2026-12-09-02: §6, §8 — suggested prices from the community list (CHANGE-0014, first slice). |
| 1.83 | 2026-12-09 | AMEND-2026-12-09-01: api-contracts §5 — version 0.5.1 (no technical-spec section changed). |
| 1.82 | 2026-12-08 | AMEND-2026-12-08-01: §9 — resolved: the sdist is an allowlist. |
| 1.81 | 2026-12-06 | AMEND-2026-12-06-01: api-contracts §5 — version 0.5.0 (no technical-spec section changed). |
| 1.80 | 2026-12-04 | AMEND-2026-12-04-19: CHANGE-0013 delivered — X as a source; spec audited; M9 met in code (§1, §6). |
| 1.79 | 2026-12-04 | AMEND-2026-12-04-18: CHANGE-0013, fourth slice — `discover` looks up X accounts (§2.1). |
| 1.78 | 2026-12-04 | AMEND-2026-12-04-17: CHANGE-0013, third slice — the X source (§2.3). |
| 1.77 | 2026-12-04 | AMEND-2026-12-04-16: CHANGE-0013, second slice — source spend counted, priced and capped; schema version 6 (§2.6). |
| 1.76 | 2026-12-04 | AMEND-2026-12-04-15: CHANGE-0013, first slice — the X settings and source prices (§2.2). |
| 1.75 | 2026-12-04 | AMEND-2026-12-04-14: CHANGE-0012 delivered — Substack, YouTube and blogs; spec audited; M8 met in code (§1.1, §5, §8). |
| 1.74 | 2026-12-04 | AMEND-2026-12-04-13: CHANGE-0012, eighth slice — `dailyscout discover` (§2.1). |
| 1.73 | 2026-12-04 | AMEND-2026-12-04-12: CHANGE-0012, seventh slice — watching relevant videos (§2.4). |
| 1.72 | 2026-12-04 | AMEND-2026-12-04-11: CHANGE-0012, sixth slice — `describe_video` on the Gemini adapter (§2.4). |
| 1.71 | 2026-12-04 | AMEND-2026-12-04-10: CHANGE-0012, fifth slice — the YouTube settings (§2.2). |
| 1.70 | 2026-12-04 | AMEND-2026-12-04-09: CHANGE-0012, fourth slice — paid Substack posts with the reader's login (§2.4, §5, §7). |
| 1.69 | 2026-12-04 | AMEND-2026-12-04-08: CHANGE-0012, third slice — `report --with-text` (§2.7). |
| 1.68 | 2026-12-04 | AMEND-2026-12-04-07: CHANGE-0012, second slice — stored text, schema version 5, retention 365 (§4.3). |
| 1.67 | 2026-12-04 | AMEND-2026-12-04-06: CHANGE-0012, first slice — feed content as article text (§2.3). |
| 1.66 | 2026-12-04 | AMEND-2026-12-04-05: CHANGE-0011 delivered — what Daily Scout costs; spec audited; M7 met in code (§2.2). |
| 1.65 | 2026-12-04 | AMEND-2026-12-04-04: CHANGE-0011, fourth slice — `dailyscout cost` (§2.1). |
| 1.64 | 2026-12-04 | AMEND-2026-12-04-03: CHANGE-0011, third slice — the usage ledger, schema version 4 (§4.3). |
| 1.63 | 2026-12-04 | AMEND-2026-12-04-02: CHANGE-0011, second slice — each command logs its cost (§6). |
| 1.62 | 2026-12-04 | AMEND-2026-12-04-01: CHANGE-0011, first slice — `prices` validated; `check` names unpriced models (§2.2). |
| 1.61 | 2026-12-03 | AMEND-2026-12-03-08: CHANGE-0010 delivered — collect every run, deliver on a schedule; spec audited (§1, §4.3). |
| 1.60 | 2026-12-03 | AMEND-2026-12-03-07: CHANGE-0010, seventh slice — reports cover collected articles (§2.7). |
| 1.59 | 2026-12-03 | AMEND-2026-12-03-06: CHANGE-0010, sixth slice — `check` shows the schedule and the next delivery (§2.1). |
| 1.58 | 2026-12-03 | AMEND-2026-12-03-05: CHANGE-0010, fifth slice — collecting every run and delivering when due (§2.6). |
| 1.57 | 2026-12-03 | AMEND-2026-12-03-04: CHANGE-0010, fourth slice — `format_period_message` on the delivery adapters (§2.5). |
| 1.56 | 2026-12-03 | AMEND-2026-12-03-03: CHANGE-0010, third slice — collected articles and the delivery log, schema version 3 (§4.3). |
| 1.55 | 2026-12-03 | AMEND-2026-12-03-02: CHANGE-0010, second slice — `schedule.py`, when a delivery is due (§2.6). |
| 1.54 | 2026-12-03 | AMEND-2026-12-03-01: CHANGE-0010, first slice — the schedule settings in the defaults and schema (§2.2). |
| 1.53 | 2026-12-01 | AMEND-2026-12-01-08: CHANGE-0009 delivered — asking the knowledge base; §1, §6, §7 and §8 audited. |
| 1.52 | 2026-12-01 | AMEND-2026-12-01-07: CHANGE-0009 — `dailyscout kb serve`, the read-only MCP server (§2.1, §2.8, §5). |
| 1.51 | 2026-12-01 | AMEND-2026-12-01-06: CHANGE-0009 — the optional `mcp` extra (§1.2). |
| 1.50 | 2026-12-01 | AMEND-2026-12-01-05: CHANGE-0009 — `dailyscout kb ask` (§2.1, §2.8, §5). |
| 1.49 | 2026-12-01 | AMEND-2026-12-01-04: CHANGE-0009 — `answer_question`: prompt, tool and answer validation (§2.4, §3.2). |
| 1.48 | 2026-12-01 | AMEND-2026-12-01-03: CHANGE-0009 — §2.8 gains asking's selection of articles. |
| 1.47 | 2026-12-01 | AMEND-2026-12-01-02: CHANGE-0009 — `ArticleStore.kb_article_texts` (api-contracts §3.5, data-model §2); no technical-spec text changes |
| 1.46 | 2026-12-01 | AMEND-2026-12-01-01: CHANGE-0009, first slice — `kb_ask_max_articles` in the defaults and schema (§2.2). |
| 1.45 | 2026-11-30 | AMEND-2026-11-30-06: CHANGE-0008 delivered — §1, §5, §6, §7 audited for `kb build`. Completes M5 in code. |
| 1.44 | 2026-11-30 | AMEND-2026-11-30-05: CHANGE-0008, fifth slice — `dailyscout kb build` (§2.1, §2.8). |
| 1.43 | 2026-11-30 | AMEND-2026-11-30-04: CHANGE-0008, fourth slice — §2.8 the knowledge-base renderer; §3.2 lists the knowledge-base methods. |
| 1.42 | 2026-11-30 | AMEND-2026-11-30-03: CHANGE-0008, third slice — `extract_mentions`: prompt, tool, answer validation and batching (§2.4). |
| 1.41 | 2026-11-30 | AMEND-2026-11-30-02: CHANGE-0008, second slice — store schema version 2: the knowledge-base tables, migrated in place and never pruned (§4.3). |
| 1.40 | 2026-11-30 | AMEND-2026-11-30-01: CHANGE-0008, first slice — `kb_path`, `kb_min_mentions` and `kb_max_articles_per_build` in the defaults and schema (§2.2). |
| 1.39 | 2026-11-29 | AMEND-2026-11-29-08: data-model §4 states the `category` string contract (ADR-0022); no technical-spec text changes |
| 1.38 | 2026-11-29 | AMEND-2026-11-29-07: brief outcome 3 cites ADR-0021's evaluation; no technical-spec text changes |
| 1.37 | 2026-11-29 | AMEND-2026-11-29-06: PRD Objective 3 gains a measurement method and target (ADR-0021); no technical-spec text changes |
| 1.36 | 2026-11-29 | AMEND-2026-11-29-05: §6 — each run logs its duration and its model usage per model (ADR-0020) |
| 1.35 | 2026-11-29 | AMEND-2026-11-29-04: §2.4 and §5 — articles reach the model as escaped elements under a data notice; §5 records ADR-0019's mitigations |
| 1.34 | 2026-11-29 | AMEND-2026-11-29-03: §2.5 and §2.7 — untrusted text is escaped on every output; only http(s) links are live (ADR-0019, #252) |
| 1.33 | 2026-11-29 | AMEND-2026-11-29-02: §2.4 — model answers are validated before they are applied (ADR-0019, #251) |
| 1.32 | 2026-11-29 | AMEND-2026-11-29-01: api-contracts §5 states the SemVer rule for the public surfaces (ADR-0018) |
| 1.31 | 2026-11-28 | AMEND-2026-11-28-11: CHANGE-0007 delivered — the §1.1 flow and the data-model lifecycle show the article-text step. Completes M4. |
| 1.30 | 2026-11-28 | AMEND-2026-11-28-10: CHANGE-0007, second slice — article text for summaries (§2.4), its bounds (§6) and untrusted input (§5). |
| 1.29 | 2026-11-28 | AMEND-2026-11-28-09: CHANGE-0007, first slice — `fetch_article_text`, `article_text_max_chars` and the `fulltext` extra, checked up front (§1.2, §2.1, §2.2). |
| 1.28 | 2026-11-28 | AMEND-2026-11-28-08: the bundled feed file is repaired — 24 feeds, all answering (§2.3, §6, §8). |
| 1.27 | 2026-11-28 | AMEND-2026-11-28-07: CHANGE-0006 delivered — audit of §1.1 and §6 for single-source claims; data-model lifecycle and dedup invariant. |
| 1.26 | 2026-11-28 | AMEND-2026-11-28-06: CHANGE-0006, second slice — a `source` list is served by `CombinedSource` (§1, §2.3). |
| 1.25 | 2026-11-28 | AMEND-2026-11-28-05: CHANGE-0006, first slice — `source` accepts a list of names, validated and resolved by `check` (§2.1, §2.2). |
| 1.24 | 2026-11-28 | AMEND-2026-11-28-04: CHANGE-0005 delivered — audit of §1, §1.1, §1.2, §2.4, §5 and §6 for claims that assumed RSS was the only source. |
| 1.23 | 2026-11-28 | AMEND-2026-11-28-03: CHANGE-0005, second slice — the `hackernews` source adapter (§2.3); §8 lists the API. |
| 1.22 | 2026-11-28 | AMEND-2026-11-28-02: CHANGE-0005, first slice — `hn_min_points` and `hn_max_stories` in the defaults and schema (§2.2). |
| 1.21 | 2026-11-28 | AMEND-2026-11-28-01: prompts omitting article URLs is an accepted limitation (§2.4); §9 has no open items. |
| 1.20 | 2026-11-27 | AMEND-2026-11-27-17: the Slack footer credits Daily Scout rather than Claude (§2.5). |
| 1.19 | 2026-11-27 | AMEND-2026-11-27-16: the redundant `e2e` CI job and its unused secrets are removed; §9.2 resolved. |
| 1.18 | 2026-11-27 | AMEND-2026-11-27-15: SMTP uses implicit TLS on port 465 (§1.2, §2.5, §5); §9.2 resolved. |
| 1.17 | 2026-11-27 | AMEND-2026-11-27-14: delivery adapters render unexpected categories under *Other* (§2.5, §2.7); §9.1 resolved. |
| 1.16 | 2026-11-27 | AMEND-2026-11-27-13: `check` resolves `store` and reports every problem in one run (§2.1); §9.5 resolved. |
| 1.15 | 2026-11-27 | AMEND-2026-11-27-12: `report` handles invalid JSON and an unknown store; §9.6 resolved. |
| 1.14 | 2026-11-27 | AMEND-2026-11-27-11: `feed_path` checked at load (§2.2); a missing optional SDK is a handled failure (§2.6); §9.6 narrowed to `report`. |
| 1.13 | 2026-11-27 | AMEND-2026-11-27-10: a delivery that cannot be recorded is reported, not a traceback (§2.6, §4.3, §9). |
| 1.12 | 2026-11-27 | AMEND-2026-11-27-09: a named config file must exist (§2.1); §9 item resolved, later items renumbered. |
| 1.11 | 2026-11-27 | AMEND-2026-11-27-08: accuracy pass — every section checked against the code; §9 gains items 5–7. |
| 1.10 | 2026-11-27 | §2.4: LLM request timeouts stated; Gemini sets 600 seconds; §9 entry resolved. NFR-001 met. |
| 1.9 | 2026-11-27 | §1.2, §2.5: the SMTP connection has a 30-second timeout; §9 entry resolved, and the Gemini timeout gap recorded. |
| 1.8 | 2026-11-27 | §2.3: feed downloads are bounded; §1.2, §5, §6 and §9 updated to match. §9 gains the SMTP timeout gap. |
| 1.7 | 2026-11-27 | CHANGE-0004 folded in: reader profile and neutral default (§2.4), profile validation (§2.2), reasoning in reports (§2.7). Also completes the §2.2 defaults table, which listed 8 of 11 keys. |
| 1.6 | 2026-11-27 | §9: four documentation divergences resolved (#133); remaining entries renumbered. |
| 1.5 | 2026-11-27 | §2.2: default config path is the working directory; §9 entry resolved. |
| 1.4 | 2026-11-27 | §9: two resolved entries moved to the resolved table (test network access, dual import path); remaining entries renumbered. |
| 1.3 | 2026-09-16 | CHANGE-0003 folded in: reporting added (§2.7), CLI corrected to four commands (§2.1). Also corrects two claims the earlier milestones falsified: the command count, stale since `check` shipped, and the `_DEFAULT_CONFIG` key count. |
| 1.2 | 2026-09-16 | CHANGE-0002 folded in: article store added (§4.3), cross-run deduplication (§2.3), durability and retention invariants (§4.1, §4.2). |
| 1.1 | 2026-09-12 | CHANGE-0001 folded in: adapter registry replaces hard-coded dispatch (§2.3, §2.4, §2.5, §2.6, §3.1, §3.4), configuration validation added (§2.2). Resolved open questions removed from §9. |

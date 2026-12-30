# API Contracts: Daily Scout

**Version:** 1.79 | **Status:** Draft | **Last Updated:** 2026-12-30
**Tech Spec Reference:** [docs/spec/technical-spec.md §3](./technical-spec.md)

> **Brownfield baseline.** Daily Scout exposes **no HTTP API**. Its public contract — the
> surface a consumer can depend on and that a change can break — is threefold:
>
> 1. the **CLI** (§1),
> 2. the **JSON configuration schema** (§2),
> 3. the four **extension base classes** third-party code subclasses (§3).
>
> This document specifies those. Anything not listed here is an implementation detail with
> no compatibility guarantee.

## 1. CLI Contract

Console script: `dailyscout = "dailyscout.cli:cli"`.

### `dailyscout run`

| Option | Type | Default | Behaviour |
|---|---|---|---|
| `--config` | path string | `None` | Config file to load |
| `--dry-run` | flag | `false` | Fetch + filter only; print to stdout; skip summarise and deliver |
| `--verbose` | flag | `false` | Root log level `DEBUG` |

<!-- AMENDED: AMEND-2026-11-27-08 -->
Config resolution, shared by `run`, `check`, `report` and the `kb` subcommands: `--config` → `$DAILYSCOUT_CONFIG` →
`config.json` in the working directory → built-in defaults. Only that implicit
`config.json` may be absent: **a file named by `--config` or `$DAILYSCOUT_CONFIG` that does
not exist is an error** (exit `1`, naming the path).

**Exit codes — the whole set:**

| Code | Meaning |
|---|---|
| `0` | Digest or alert delivered, or `--dry-run` completed; with stakes, also a run that looked and found nothing for the reader (ADR-0036) |
| `1` | Invalid configuration or JSON; unknown adapter or store name; missing credential; store cannot be opened; no articles fetched; every fetched article already delivered; nothing survived filtering; `deliver()` returned `False`; an alert was refused, even when the digest was delivered; or a digest or an alert was delivered but could not be recorded |
| `2` | Command-line usage error (reported by Click) |

An uncaught exception prints a traceback and **also** exits `1`, so the exit code alone does
not distinguish a handled failure from a crash. A missing credential raises
`MissingCredentialError` for every built-in adapter, including email, and is handled.

**Stdout contract (dry-run only):** a header line
`[dry-run] {n} articles passed filtering:` followed by one `  [{category}] {title}` line per
article. Everything else goes to the logger on stderr.
<!-- AMENDED: AMEND-2026-12-29-03 --> With stakes, lines starting `[dry-run]` before it say which impacts were
found, which would be sent now as an alert and to which platform, and how many would open the
digest or wait for the next one (ADR-0035), <!-- AMENDED: AMEND-2026-12-29-07 --> and what was checked (ADR-0036).

**With stakes set,** *no articles fetched*, *already delivered* and *nothing survived filtering*
are not failures (ADR-0036). A run exits `1` instead when it could not look: when no source
answered, when there were new articles and the model scored none of them, <!-- AMENDED: AMEND-2026-12-30-01 --> or when it judged
none of those that may concern a stake.

### `dailyscout init`

No options. Writes `config.json` into the **current working directory** from the default
keys. Prints a skip message and exits `0` if the file already exists. Never overwrites.

There is no `--version` option.

### `dailyscout check`

| Option | Type | Default | Behaviour |
|---|---|---|---|
| `--config` | path string | `None` | Config file to validate |

<!-- AMENDED: AMEND-2026-11-27-08 -->
<!-- AMENDED: AMEND-2026-11-27-13 -->
Validates the resolved configuration and reports **every** problem in one run, under one
heading naming the file: schema problems — including that a configured `feed_path` names a
readable JSON file — and the `source`, `llm_provider`, `delivery_platform` and `store` names
resolved against their registries, every name of a `source` list included. A key the schema already reported is not reported again
as an unknown name. When there are no problems, it lists the environment variables the LLM
and delivery adapters require, each marked `[set]` or `[NOT SET]`; **values are never read
or displayed**, so the output is safe to share. Makes no network call and constructs no
adapter. Exits `1` on any problem.

<!-- AMENDED: AMEND-2026-12-03-06 -->
With `delivery_schedule` `weekly` or `monthly`, a valid configuration's output also has a
`Delivery schedule:` line (the schedule, its day and `00:00 UTC`) and a `Next delivery:`
line: the date of the next boundary with the last delivery's date, or `the next run` when
a delivery is due or none has been made. The last delivery is read from the SQLite store's
file, read-only; `check` never creates or changes it.

`dailyscout validate` is an alias for `check`, with the same options and behaviour.

### `dailyscout report`

| Option | Type | Default | Behaviour |
|---|---|---|---|
| `--config` | path string | `None` | Config file to load |
| `--since` | period | `30d` | How far back to report: `7d`, `2w`, `3m` |
| `--with-text` | flag | `false` | Show each article's stored text below its summary, quoted and escaped (ADR-0027) |

<!-- AMENDED: AMEND-2026-11-27-08 -->
Prints a Markdown period report from stored history to stdout. **Contacts no source and
constructs no delivery adapter.** <!-- AMENDED: AMEND-2026-12-03-07 --> Articles collected in
the window by a weekly or monthly schedule but never delivered are listed too, marked
*collected, not delivered*, and counted apart in the header (ADR-0025). Exits `0` on
success — **including an empty period**, since
"nothing was delivered" is an answer rather than a failure — and `1` when the period cannot be
parsed, the configuration is invalid or not valid JSON, the `store` name is unknown, or the
store cannot be opened or read — each as a one-line error naming the cause.

### `dailyscout impact`

<!-- AMENDED: AMEND-2026-12-29-08 -->
| Option | Type | Default | Behaviour |
|---|---|---|---|
| `--stake` | string | *(all)* | Only this stake, ignoring case; it may have ended or been removed |
| `--since` | period | `90d` | How far back: `30d`, `12w`, `6m` |
| `--near-misses` | flag | `false` | List instead the articles set aside, each with its reason |
| `--format` | `text` \| `markdown` | `text` | Plain text, or Markdown to keep |
| `--config` | path string | `None` | Config file to load |

Prints the impacts recorded for the reader's stakes, and what was checked (ADR-0036). Calls no
model, contacts nothing and writes nothing. Exits `0` with or without results, and `1` for a
stake that is neither set nor recorded, naming those that are, for an invalid configuration, or
for a store that cannot be read or keeps no impacts.

### `dailyscout discover`

| Argument | Type | Behaviour |
|---|---|---|
| `URL` | http(s) address | A blog, Substack publication or YouTube channel page, or a feed |

<!-- AMENDED: AMEND-2026-12-04-13 -->
Prints to stdout a JSON list of feed-file entries, `{"name", "url", "description"}`, one per
RSS or Atom feed the page announces, in page order (ADR-0027). A YouTube `/channel/UC…`
address is mapped without a request; a feed's own address is reported as itself. Reads
one page, bounded like a feed; writes nothing. Exits `0` with at least one entry, and `1`
with a one-line error when the address is not `http(s)`, the page cannot be read, or it
announces no feed.

<!-- AMENDED: AMEND-2026-12-04-18 -->
For an X profile address (`https://x.com/<handle>`, or `twitter.com`), it instead looks the
account up with `X_BEARER_TOKEN`, prints `[{"username", "id"}]` for `x.accounts`, and says on
stderr that the lookup was one paid user read (ADR-0028). Without the token, or for an
unknown account, it exits `1`.

### `dailyscout cost`

| Option | Type | Default | Behaviour |
|---|---|---|---|
| `--config` | path string | `None` | Config file, resolved as for `report` |
| `--since` | period | `30d` | How far back: `7d`, `2w` or `3m`, as for `report` |

<!-- AMENDED: AMEND-2026-12-04-04 -->
Prints, as plain text on stdout, what Daily Scout cost over the window, from the usage
ledger costed at the prices configured now (ADR-0026): a `Total:` line, a `By model:` list
(calls, input and output tokens, cost or `no price`), a `By command:` list, and, when
anything is priced, `Average per day:` and `A 30-day month at that average:`. Amounts are
`<n.nnnn> <currency>`. Reads only; contacts no provider. Exits `0` on success, including an
empty window (`No usage was kept in this period.`), and `1` on an invalid period or
configuration, or a store that cannot be opened or keeps no usage.

### `dailyscout prices suggest`

| Option | Type | Default | Behaviour |
|---|---|---|---|
| `--config` | path string | `None` | Config file, resolved as for `run` |

<!-- AMENDED: AMEND-2026-12-09-03 -->
Prints, as plain text on stdout, prices for the configured models suggested by LiteLLM's
community price list (ADR-0029): the list's address and when it was read, a `"prices"`
block (`currency` `USD`, `models` with per-million `input` and `output`) to paste, and a
`!` line per unknown model, differing configured price, long-context tier, and non-`USD`
currency. Reads the list once; writes nothing. Exits `0` when the list was read, even if
it prices no configured model, and `1` on an invalid configuration or a list that cannot
be read or parsed.

### `dailyscout kb build`

| Option | Type | Default | Behaviour |
|---|---|---|---|
| `--config` | path string | `None` | Config file to load, resolved as for `run` |
| `--verbose` | flag | `false` | Root log level `DEBUG` |

<!-- AMENDED: AMEND-2026-11-30-05 -->
Builds or updates the knowledge base under `kb_path` (ADR-0023, technical-spec §2.8): sends
articles not yet extracted to the model, at most `kb_max_articles_per_build`, then writes
every page from the store. Exits `0` on success, including when there is nothing to build
from yet, and `1` on an invalid configuration, a store or provider that cannot be used or
does not support the knowledge base, a file in the way that the build did not write, or a
build in which no new article could be extracted. Never invoked by `run`.

### `dailyscout kb ask QUESTION`

| Argument / option | Type | Default | Behaviour |
|---|---|---|---|
| `QUESTION` | string | — | The question; at most 500 characters |
| `--format` | `text` or `markdown` | `text` | Plain text, or Markdown escaped as the knowledge-base pages are (ADR-0032) <!-- AMENDED: AMEND-2026-12-17-08 --> |
| `--config` | path string | `None` | Config file to load, resolved as for `run` |
| `--verbose` | flag | `false` | Root log level `DEBUG` |

<!-- AMENDED: AMEND-2026-12-01-05 -->
Answers the question from the knowledge base (ADR-0024, technical-spec §2.8) and prints
plain text to stdout: each sentence with its citation numbers, <!-- AMENDED: AMEND-2026-12-17-07 --> a
`Based on …` line of figures counted from the selection, then `Sources:` listing each
cited article's title, source, delivery date and `http(s)` link. Calls the model at most
once to answer, <!-- AMENDED: AMEND-2026-12-17-06 --> after one small planning call when `kb_ask_plan`
is on (the default); with it off, not at all when no stored article shares a word with the
question. Exits `0` when
it prints an answer, says the knowledge base holds nothing about the question, or says the
articles do not answer it; exits `1` when no knowledge base has been built, the question is
empty or too long, or the configuration, store, provider or call fails. Writes nothing.

<!-- AMENDED: AMEND-2026-12-17-05 -->
### `dailyscout kb trends`

| Option | Type | Default | Behaviour |
|---|---|---|---|
| `--since` | period string | `90d` | The window compared with the one before it: `<n>d`, `<n>w` or `<n>m`, as for `report` |
| `--about` | string | `None` | Count only the articles these words select, as `kb ask` would without a plan |
| `--area` | one of the seven areas, any case | `None` | Count only the articles concerning that area |
| `--limit` | int, 1–100 | `15` | Most topics and organisations listed, each |
| `--config` | path string | `None` | Config file to load, resolved as for `run` |
| `--verbose` | flag | `false` | Root log level `DEBUG` |

Prints, as plain text, the topics and organisations named by at least 2 articles read in the
last window, ranked by the rise against the window before (then the recent count, then the
name), each with both counts, the rise as a signed number and its three latest articles
(ADR-0032, technical-spec §2.8). Calls no model and writes nothing. Exits `0` with a result
or "Nothing has risen"; `1` with no knowledge base built, or on a configuration or store
failure; `2` for an unknown area or a period it cannot read.

### `dailyscout kb serve`

| Option | Type | Default | Behaviour |
|---|---|---|---|
| `--config` | path string | `None` | Config file to load, resolved as for `run` |
| `--verbose` | flag | `false` | Root log level `DEBUG` |

<!-- AMENDED: AMEND-2026-12-01-07 -->
Serves the knowledge base to an MCP client over stdio until it disconnects (ADR-0024,
technical-spec §2.8); needs the `mcp` extra (`pip install "dailyscout[mcp]"`). Exits `1`
without the extra, naming that command, or with an invalid configuration; `0` when the
client disconnects. Logs go to stderr. Its tools are a public contract:

| Tool | Arguments | Result |
|---|---|---|
| `search` | `query: str`, `limit: int \| null` | `{"articles": [{"number", "title", "link", "source", "delivered", "was_delivered", "statements": [{"organisation", "statement"}], "themes", "topics": [{"topic", "statement"}], "places": [{"place", "statement"}], "areas", "summary", "reason"}]}` <!-- AMENDED: AMEND-2026-12-17-08 --> |
| `read_page` | `path: str` | `{"path", "markdown"}` |
| `trends` | `since_days: int` (1–3650, default 90), `about: str \| null`, `area: str \| null`, `limit: int` (1–100, default 15) | `{"since_days", "about", "area", "articles_counted", "topics": [{"name", "recent", "earlier", "rise", "latest": [{"title", "link", "source", "date", "delivered"}]}], "organisations": [...]}` <!-- AMENDED: AMEND-2026-12-17-05 --> |
| `impact` | `stake: str \| null`, `since_days: int` (1–3650, default 90), `near_misses: bool` (default `false`) | `{"since", "until", "stakes": [{"stake", "impacts": [{"date", "level": "direct" \| "possible", "confirmed", "effect", "quote", "articles": [{"title", "source", "link"}], "other_reports": [{"date", "articles"}]}]}], "near_misses": [{"date", "stakes", "article", "reason"}] \| null, "checked"}` <!-- AMENDED: AMEND-2026-12-29-10 --> |
| `ask` | `question: str` | `{"status": "answered" \| "nothing" \| "unanswered", "message", "sentences": [{"text", "sources": [int]}], "sections": [{"heading", "sentences": [{"text", "sources"}]}], "suggestions": [{"text", "sources"}], "figures": {"articles", "earliest", "latest", "by_area": [{"area", "articles"}], "no_area", "missing_areas", "topics": [{"topic", "articles"}], "text"} \| null, "sources": [{"number", "title", "link", "source", "delivered", "was_delivered", "areas"}]}` <!-- AMENDED: AMEND-2026-12-17-08 --> |

`link` is `null` unless it is `http(s)`; `source`, `summary` and `reason` may be `null`;
`message` is `null` when answered. A problem is a tool error carrying one line. No tool
writes anything.

## 2. Configuration Schema

<!-- AMENDED: AMEND-2026-11-27-08 -->
JSON object. `_`-prefixed documentation keys are stripped, the rest **shallow-merged** over
the defaults, and the result validated against the schema declared in `config_schema.py`.
Unknown top-level keys warn rather than fail.

| Key | Type | Default | Consumed by |
|---|---|---|---|
| `top_n_stories` | int | `10` | LLM filter — truncation |
| `hours_back` | int | `24` | RSS — recency window |
| `min_relevance_score` | int | `5` | LLM filter — survival threshold |
| `batch_size` | int | `5` | LLM filter — articles per call |
| `entries_per_feed` | int | `20` | RSS — per-feed cap |
| `llm_provider` | string | `"claude"` | `claude` \| `openai` \| `gemini` \| `litellm` |
| `model` | string | the provider's own (technical-spec §2.2); `"claude-sonnet-5-6"` for `claude` | Both LLM tasks unless overridden |
| `retry_max_attempts` | int | `3` | LLM calls **only** |
| `delivery_platform` | string | *(absent; falls back to `"slack"`)* | `slack` \| `teams` \| `googlechat` \| `email` |
| `batch_sleep_seconds` | float | *(absent; falls back to `1.0`)* | Pause between successful batches |
| `model_filter` | string | *(absent; falls back to `model`)* | Filter task |
| `model_summarize` | string | *(absent; falls back to `model`)* | Summarise task |
| `profile` | object | *(absent)* | Who is reading: `role`, `sector`, `region`, `interests`, `ignore`, `watch` (ADR-0013) |
| `user_context` | object | *(absent)* | **Deprecated** — mapped onto `profile` with a warning |
| `source` | string or list of strings | `"rss"` | Selects the source adapter: `rss` \| `hackernews` \| `x` \| `papers`; a list names several, each once (ADR-0015, ADR-0028, ADR-0030) |
| `feed_path` | string | *(absent; uses the packaged feed file)* | Custom feed file |
| `feed_collections` | list of strings | *(absent)* | Bundled feed collections to read: `default` and the collections the package ships, merged with `feed_path` when both are set (ADR-0033) <!-- AMENDED: AMEND-2026-12-17-10 --> |
| `store` | string | `"sqlite"` | Selects the article store backend |
| `store_path` | string | *(`$XDG_DATA_HOME/dailyscout/articles.db`, else `~/.local/share/dailyscout/articles.db`, on every platform)* | Article store location |
| `retention_days` | int | `365` | History older than this is pruned (90 before ADR-0027) |
| `hn_min_points` | int | `100` | Hacker News — a story needs at least this many points; ≥ 0 (ADR-0014) |
| `hn_max_stories` | int | `30` | Hacker News — at most this many stories per run; 1–1000 (ADR-0014) |
| `fetch_article_text` | bool | `false` | Read each digest article's page before summarising; needs the `fulltext` extra (ADR-0017) |
| `article_text_max_chars` | int | `4000` | Longest article text given to the model per article; 500–20000 (ADR-0017) |
| `kb_path` | string | *(a `knowledge-base` directory beside the store file)* | Where `kb build` writes the knowledge base (ADR-0023) |
| `kb_min_mentions` | int | `3` | Distinct citing articles an organisation needs for a page; ≥ 1 (ADR-0023) |
| `kb_max_articles_per_build` | int | `300` | Most articles one `kb build` sends to the model; ≥ 1 (ADR-0023) |
| `kb_scope` | string | `"delivered"` | What the knowledge base learns from: `"delivered"` articles, or every relevant one a run scored, `"kept"` (ADR-0031) <!-- AMENDED: AMEND-2026-12-17-03 --> |
| `kb_ask_max_articles` | int | `30` | Most articles one question to the knowledge base sends to the model; ≥ 1 (ADR-0024; 20 before ADR-0032) <!-- AMENDED: AMEND-2026-12-17-07 --> |
| `kb_ask_plan` | bool | `true` | Whether one small call plans the search before a question is answered (ADR-0032) <!-- AMENDED: AMEND-2026-12-17-06 --> |
| `delivery_schedule` | string | `"daily"` | When a run delivers: `daily` (every run), `once-daily` (one digest a day, however often it runs; ADR-0035) <!-- AMENDED: AMEND-2026-12-29-04 -->, `weekly` or `monthly` (ADR-0025) |
| `delivery_weekday` | string | `"monday"` | The day of a weekly delivery, `monday` … `sunday` (ADR-0025) |
| `delivery_day` | int | `1` | The day of the month of a monthly delivery; 1–28 (ADR-0025) |
| `delivery_hour` | int | `0` | The hour of a once-daily delivery, in UTC; 0–23 (ADR-0035) <!-- AMENDED: AMEND-2026-12-29-04 --> |
| `collect_max_per_run` | int | `30` | Most relevant articles a run collects on any schedule but `daily`; ≥ 1 (ADR-0025) |
| `youtube_video_analysis` | bool | `false` | Watch relevant YouTube videos with a Gemini model (ADR-0027) |
| `youtube_video_model` | string | *(absent)* | The Gemini model that watches them; required when analysis is on (ADR-0027) |
| `youtube_max_videos_per_run` | int | `3` | Most videos watched per run; ≥ 1 (ADR-0027) |
| `stakes` | list or string | *(absent)* | What the reader has at stake: at most 10 of `{"name", "about", "depends_on", "changes_if", "until"}`, or the path of a JSON file holding that list. `name` (≤ 60 characters, unique) and `about` (≤ 300) are required; `depends_on` and `changes_if` are lists of at most 10 strings (≤ 80); `until` is a `YYYY-MM-DD` date. Unknown fields are errors (ADR-0034) <!-- AMENDED: AMEND-2026-12-25-02 --> |
| `impact_max_per_run` | int | `20` | Most articles one run judges against the stakes; ≥ 1 (ADR-0034) <!-- AMENDED: AMEND-2026-12-25-02 --> |
| `alerts` | object | *(absent; as below)* | What may interrupt the reader: `max_per_day` (int, 0–20 impacts in any 24 hours, default 3; 0 sends none) and `delivery_platform` (a registered adapter, default the digest's). Inert without `stakes`. Unknown fields are errors (ADR-0035) <!-- AMENDED: AMEND-2026-12-29-03 --> |
| `quiet_note` | bool | `true` | Whether an empty digest is replaced by a note of what was checked. Inert without `stakes`; a note that Daily Scout could not check is always sent (ADR-0036) <!-- AMENDED: AMEND-2026-12-29-07 --> |
| `x` | object | *(absent)* | The X source: `accounts` (`[{"username", "id"}]`), `include_replies`, `include_reposts` (bool, default `false`), `max_posts_per_run` (int ≥ 1, default 100), `monthly_budget` (number ≥ 0, needs `prices.sources.x.post_read`). Unknown fields are errors (ADR-0028) |
| `papers` | object | *(absent)* | Research papers: `disciplines` (list of ids, required and non-empty with `papers` among the sources; the ids are this contract, the catalogs serving them are not), `max_per_run` (int ≥ 1, default 200), `contact_email` (string, sent to Crossref only). Unknown fields and unknown ids are errors (ADR-0030) |
| `prices` | object | *(absent)* | The reader's prices: `currency` (three letters, default `USD`), `models` (`{name: {"input": n, "output": n}}`, per million tokens, ≥ 0) and `sources` (`{name: {unit: n}}`, per unit, ≥ 0; ADR-0028). Unknown fields are errors (ADR-0026) |

`profile` describes the reader. Every field is optional; `role`, `sector` and `region` are
strings, and `interests`, `ignore` and `watch` lists of non-empty strings. **An unknown field
inside `profile` is an error**, unlike an unknown top-level key. Without a profile, articles
are judged for general interest with no country, region or industry assumed.

`user_context` (`industry`, `region`, `focus`) is **deprecated**: it is mapped onto a profile
(`industry` → `sector`, `focus` → `interests` split on commas) with a warning, and ignored when
`profile` has at least one non-empty field. Neither object has a default value; each is taken
as supplied.

**Unrecognised values raise.** `llm_provider`, `delivery_platform`, `source` and `store` are
resolved through their registries; an unknown name raises `AdapterNotFoundError` listing the
valid names.

Configuration is **validated against a declared schema** before any adapter is built: wrong
types, out-of-range values and empty strings are all reported, and `_`-prefixed
documentation keys are stripped. An unknown key warns rather than failing. `dailyscout
check` runs this validation without executing the pipeline.

## 3. Adapter Interfaces

<!-- AMENDED: AMEND-2026-11-27-08 -->
The extension contract. All four are `abc.ABC` subclasses in
`src/dailyscout/{sources,llm,delivery,store}/base.py`. Each also defines a classmethod
`from_env()`, which the registry factories call to construct it; the default returns `cls()`,
and an adapter that needs credentials overrides it (§3.4).

### 3.1 `SourceAdapter`

```python
@abstractmethod
def fetch(self, config: dict[str, Any]) -> list[NewsArticle]: ...
```

Returns articles with source fields populated and LLM fields at their defaults. Implementors
own recency filtering and within-run deduplication; deduplication across runs is done by the
pipeline against the article store (§3.5). Implementations: `RSSSource`, `HackerNewsSource`,
<!-- AMENDED: AMEND-2026-12-30-02 --> `PapersSource` and `XSource`, the one paid source (ADR-0028).

```python
# Paid sources (ADR-0028); not abstract.
def usage(self) -> dict[str, int]: ...
def set_budget(self, remaining: float | None, prices: dict[str, float]) -> None: ...
def parts(self, name: str) -> list[tuple[str, SourceAdapter]]: ...

# Not abstract (ADR-0036); raises NotImplementedError unless overridden.
def checks(self) -> list[SourceCheck]: ...
```

<!-- AMENDED: AMEND-2026-12-04-16 -->
`usage` returns the paid units the adapter used in the run, such as `{"post_read": 87}`;
by default nothing. `set_budget` is called before `fetch` with what is left of the source's
monthly budget (`None` without one) and its prices per unit; by default it is ignored, and a
paid source must not spend past it. `parts` returns the adapter's configured sources by
name: itself under the given name, or a `CombinedSource`'s listed parts.
<!-- AMENDED: AMEND-2026-12-29-06 --> `checks` returns one `SourceCheck(name, answered, articles, problem)` for each
feed, account or catalog the last `fetch` asked (technical-spec §2.3).

### 3.2 `LLMAdapter`

```python
@abstractmethod
def filter_and_categorize(self, articles: list[NewsArticle],
                          config: dict[str, Any]) -> list[NewsArticle]: ...

@abstractmethod
def generate_summaries(self, articles: list[NewsArticle],
                       config: dict[str, Any]) -> list[NewsArticle]: ...

# Concrete (ADR-0020); subclasses inherit both.
def usage(self) -> LLMUsage | None: ...          # dict[str, ModelUsage], per model
def _record_usage(self, model: str, input_tokens: Any, output_tokens: Any) -> None: ...

# Not abstract (ADR-0023); raises NotImplementedError unless overridden.
def extract_mentions(self, articles: list[NewsArticle],
                     config: dict[str, Any]) -> list[ArticleMentions]: ...

# Not abstract (ADR-0024); raises NotImplementedError unless overridden.
def answer_question(self, question: str, articles: list[NewsArticle],
                    config: dict[str, Any]) -> KBAnswer: ...

# Not abstract (ADR-0032); raises NotImplementedError unless overridden.
def plan_question(self, question: str, config: dict[str, Any]) -> QuestionPlan: ...

# Judging impact (ADR-0034); not abstract.
def assess_impact(self, articles: list[NewsArticle], stakes: list[Stake],
                  earlier: list[Impact], config: dict[str, Any]) -> list[Impact]: ...

# Watching a video (ADR-0027); not abstract.
def describe_video(self, url: str, config: dict[str, Any]) -> str | None: ...
```

<!-- AMENDED: AMEND-2026-12-17-06 -->
`plan_question` returns a validated `QuestionPlan(terms, areas, focus_area, since_days,
wants_suggestions)` from `dailyscout.llm.base`: at most 24 search terms of at most 40
characters, areas and a focus area from the seven of ADR-0031, `since_days` from 1 to 3650
or `None`, and a boolean. It raises if the call fails or carries no plan, so asking can fall
back to the question's own words. The default raises `NotImplementedError` naming the
adapter; asking then searches without a plan. All four built-in adapters implement it.

<!-- AMENDED: AMEND-2026-12-25-04 -->
`assess_impact` returns one `Impact` per event and stake, `direct` or `possible`, and one of
level `none` per article set aside, whose `effect` is the reason and whose `stake` is empty.
`quote` is set only when it was found in the first of `articles`, and `confirmed` says so.
`repeats` is the id of a recorded impact in `earlier`. An article in none of them was not
judged. A failed call is logged, not raised. The default raises `NotImplementedError`
naming the adapter. All four built-in adapters implement it.

<!-- AMENDED: AMEND-2026-12-04-11 -->
`describe_video` returns a plain-text account of the public video at `url`, capped at
`article_text_max_chars`, or `None` when the model gave none; it raises if the call fails.
The default raises `NotImplementedError` naming the adapter. Only `GeminiAdapter` implements
it, with `youtube_video_model`.

<!-- AMENDED: AMEND-2026-11-30-03 -->
`extract_mentions` returns an `ArticleMentions(article, organisations, themes)` for every
article it processed, in input order: `organisations` a list of
`OrganisationMention(name, statement)`, at most once per name ignoring case, with a name of
at most 80 characters and a statement of at most 300; `themes` the profile `interests` the
article concerns, spelt as in the profile. An article missing from the result was not
processed and may be sent again. The default implementation raises `NotImplementedError`
naming the adapter, so an adapter written before it keeps working and `dailyscout kb build`
reports it unsupported. All four built-in adapters implement it.
<!-- AMENDED: AMEND-2026-12-17-02 --> Since ADR-0031, `ArticleMentions` also has `topics` and `places`,
each a list of at most five `Mention(name, statement)` (`Mention` is `OrganisationMention`),
with a name of at most 60 characters and a statement of at most 300, once per name ignoring
case; both default to empty, so an adapter that sets neither keeps working.

<!-- AMENDED: AMEND-2026-12-01-04 -->
`answer_question` answers a question of at most 500 characters from the given articles
alone, numbered from 1 in the order given. It returns a `KBAnswer(articles, answerable,
sentences)`: `articles` as passed; `answerable` whether the model said they answer the
question; `sentences` a list of `AnswerSentence(text, articles)`, each of at most 400
characters and citing at least one article number of the call, at most 12. `answered` is
true when `answerable` and a sentence survived. A provider failure raises. The default
raises `NotImplementedError` naming the adapter; all four built-in adapters implement it.
`KBAnswer` and `AnswerSentence` live in `dailyscout.llm.base`.
<!-- AMENDED: AMEND-2026-12-17-08 --> Since ADR-0032, `KBAnswer` also has `sections`, a list of
`AnswerSection(heading, sentences)` (at most 6, with at most 24 sentences in all, which
`sentences` lists in order), and `suggestions`, at most 5 `AnswerSentence`s; both default to
empty, and `parts()` shows an answer with sentences alone as one section without a heading.
`cited()` includes the suggestions' citations. `config` may carry `kb_answer_context`, set
by asking: `figures` (text counted by code), `suggestions` (bool), `focus_area` and `areas`;
the built-in adapters pass `config` to `llm/_answer.py`, which reads it, and an adapter that
ignores it answers without suggestions.

<!-- AMENDED: AMEND-2026-11-29-05 -->
`usage()` returns the calls and tokens the adapter recorded, per model, or `None` when it
recorded nothing. `ModelUsage` has `calls`, `input_tokens`, `output_tokens` and
`calls_without_counts`. Subclasses call `_record_usage` once per successful response; a
count that is not an integer is recorded as missing, never as zero.

`filter_and_categorize` must return at most `top_n_stories` articles, each scoring at least
`min_relevance_score` and not categorised `Skip`, sorted by descending score.
`generate_summaries` must guarantee a non-`None` `summary` on every returned article,
falling back to a truncated description. Implementations: `ClaudeAdapter`, `OpenAIAdapter`,
`GeminiAdapter`, `LiteLLMAdapter`.

<!-- AMENDED: AMEND-2026-12-25-03 -->
With `stakes` configured (ADR-0034), `filter_and_categorize` also sets `NewsArticle.stakes`,
the names of the watched stakes each article may concern, on **every** article it scored,
returned or not. The built-in adapters all do. An adapter that does not leaves every article
unmarked, so nothing is judged.

### 3.3 `DeliveryAdapter`

```python
@abstractmethod
def format_message(self, articles: list[NewsArticle]) -> Any: ...

@abstractmethod
def deliver(self, message: Any) -> bool: ...

# Scheduled delivery (ADR-0025); not abstract.
def format_period_message(self, articles: list[NewsArticle], title: str) -> Any: ...

# Alerts, digests with impacts and quiet notes (ADR-0035); not abstract.
def supports_briefing(self) -> bool: ...
def format_briefing(self, briefing: Briefing) -> Any: ...
```

<!-- AMENDED: AMEND-2026-12-03-04 -->
`format_period_message` formats a scheduled delivery headed by `title`, which names its
period. By default it returns `format_message(articles)`, so an adapter written before it
delivers a scheduled digest without the heading. The four built-ins use the title in place
of their daily heading.

`format_message` returns a platform-specific payload — the base type is `Any`; the webhook
adapters narrow it to `dict[str, Any]` and `EmailAdapter` to `MIMEMultipart`. `deliver`
returns success as a bare `bool`; **no error detail reaches the caller**. Implementations:
`SlackAdapter`, `TeamsAdapter`, `GoogleChatAdapter`, `EmailAdapter`.

<!-- AMENDED: AMEND-2026-12-27-03 -->
`format_briefing` formats a `Briefing(title, impacts, articles, coverage)` into a payload for
`deliver`. `supports_briefing` returns `False` and `format_briefing` raises
`NotImplementedError` unless overridden; the four built-ins override both. An implementation
shows every impact with its stake, its level in words, its effect, its quote when it has one,
and every article with its link, and escapes every field. Neither is called unless stakes are
set, so an adapter written before them is called as before.

### 3.4 Registration

Adapters are resolved through a registry (`dailyscout.plugins`), not by hard-coded dispatch.

**Built-ins register lazily**, as an import path rather than an imported object, so an
unselected provider's SDK is never imported:

```python
LLM_REGISTRY.register_lazy("openai", ".llm.openai:OpenAIAdapter")
```

Targets are **package-relative**, so a built-in resolves within whichever package name the
caller imported — `dailyscout` from an installed wheel, `src.dailyscout` from a checkout.

**Third parties register through entry points**, discovered once on first lookup:

| Group | Interface |
| --- | --- |
| `dailyscout.llm` | `LLMAdapter` |
| `dailyscout.delivery` | `DeliveryAdapter` |
| `dailyscout.sources` | `SourceAdapter` |
| `dailyscout.stores` | `ArticleStore` |

A third-party name colliding with a built-in raises `AdapterConflictError` rather than
silently overriding it. A plugin that fails to load is logged and skipped.

Selection goes through `create_llm(config)`, `create_delivery(config)`,
`create_source(config)` and `create_store(config)`. **An unrecognised name raises `AdapterNotFoundError`** listing the
registered names — it does not fall back to a default.

When `source` is a list, `create_source` resolves and constructs every listed name and
returns a `CombinedSource`, a `SourceAdapter` that merges their articles (ADR-0015). It is
not registered and cannot be named in configuration; a third-party source combines with the
built-ins like any other name.

Each adapter constructs itself from the environment via `from_env()` and raises
`MissingCredentialError`, naming the variable, when a credential is absent. Credential
knowledge therefore lives with the adapter, so a third-party adapter may require credentials
this project has never heard of.

ADR-0010 records this design and supersedes ADR-0002.

### 3.5 `ArticleStore`

```python
@abstractmethod
def open(self, config: dict[str, Any]) -> None: ...

@abstractmethod
def has_delivered(self, link: str) -> bool: ...

@abstractmethod
def record_delivery(self, articles: list[NewsArticle]) -> None: ...

@abstractmethod
def delivered_between(self, start: datetime, end: datetime) -> list[NewsArticle]: ...

@abstractmethod
def prune(self, older_than: datetime) -> int: ...

@abstractmethod
def close(self) -> None: ...

# The knowledge base (ADR-0023, ADR-0031); not abstract.
def kb_pending(self, limit: int, scope: str = "delivered") -> list[KBPending]: ...
def kb_pending_count(self, scope: str = "delivered") -> int: ...
def kb_sync_delivered(self) -> int: ...
def kb_record_build(self, finished_at: str, extracted: list[KBPending], mentions: list[KBMention]) -> int | None: ...
def kb_snapshot(self) -> KBSnapshot: ...

# Asking the knowledge base (ADR-0024); not abstract.
def kb_article_texts(self, links: list[str]) -> dict[str, tuple[str | None, str | None]]: ...

# Collection and scheduled delivery (ADR-0025); not abstract.
def supports_collection(self) -> bool: ...
def record_collection(self, articles: list[NewsArticle], at: datetime | None = None) -> None: ...
def has_collected(self, link: str) -> bool: ...
def collected_since(self, start: datetime) -> list[NewsArticle]: ...
def collected_between(self, start: datetime, end: datetime) -> list[NewsArticle]: ...
def last_delivery_at(self) -> datetime | None: ...
def record_empty_delivery(self, at: datetime | None = None) -> None: ...

# Kept articles (ADR-0031); not abstract.
def record_kept(self, articles: list[NewsArticle], at: datetime | None = None) -> None: ...

# The usage ledger (ADR-0026); not abstract.
def record_usage(self, command: str, usage: dict[str, ModelUsage], at: datetime | None = None) -> None: ...
def usage_between(self, start: datetime, end: datetime) -> list[UsageEntry]: ...
def record_source_usage(self, command: str, source: str, units: dict[str, int], at: datetime | None = None) -> None: ...

# Impact on the reader's stakes (ADR-0034, ADR-0035, ADR-0036); not abstract.
def supports_impact(self) -> bool: ...
def record_impacts(self, impacts: list[Impact], checks: list[ImpactCheck], at: datetime | None = None) -> list[Impact]: ...
def impacts_between(self, start: datetime, end: datetime, stake: str | None = None) -> list[Impact]: ...
def untold_impacts(self) -> list[Impact]: ...
def record_told(self, ids: list[int], by: str, articles: list[NewsArticle], at: datetime | None = None) -> None: ...
def told_since(self, start: datetime, by: str = "alert") -> int: ...
def checks_between(self, start: datetime, end: datetime, outcome: str) -> list[ImpactCheck]: ...
def pending_checks(self) -> list[ImpactCheck]: ...
def judged_links(self, links: list[str]) -> set[str]: ...
def record_coverage(self, coverage: Coverage) -> None: ...
def coverage_between(self, start: datetime, end: datetime) -> list[Coverage]: ...

# Links scored as irrelevant (ADR-0035); not abstract.
def remember_scored(self, links: list[str], fingerprint: str, at: datetime | None = None) -> None: ...
def scored_links(self, links: list[str], fingerprint: str) -> set[str]: ...
```

<!-- AMENDED: AMEND-2026-12-04-03 -->
`record_usage` keeps what a command (`run`, `kb build` or `kb ask`) used of each model; by
default it keeps nothing. `usage_between` returns the entries kept in `[start, end)`, oldest
first, each a `UsageEntry(recorded_at, command, model, calls, input_tokens, output_tokens,
calls_without_counts, kind, unit)` from `dailyscout.store.base`, `kind` being `model` or
`source` (ADR-0028); by default it raises
`NotImplementedError` naming the store. No money is stored. <!-- AMENDED: AMEND-2026-12-04-16 -->
`record_source_usage` keeps a paid source's units as entries of kind `source`: the source's
name in `model`, the unit in `unit`, the count in `calls`; by default it keeps nothing.

<!-- AMENDED: AMEND-2026-11-30-02, AMEND-2026-11-30-04 -->
The `kb_*` methods raise `NotImplementedError` naming the store unless overridden, so a
store written before them keeps working and `dailyscout kb build` reports it unsupported.
`kb_pending` returns delivered articles never sent for extraction, oldest delivery first and
one per link, each as a `KBPending(article, delivered_at)`. `kb_record_build` records, in
one transaction, a build, a `KBCitation` and an extracted mark for every article in
`extracted` (with or without mentions), and the given `KBMention`s; it returns the build id,
or `None` having recorded nothing when `extracted` is empty. `kb_snapshot` returns every
citation and mention, each with its `build_id`, and every build, in a fixed order. The
dataclasses live in `dailyscout.store.base`.

<!-- AMENDED: AMEND-2026-12-17-01 -->
Since ADR-0031, `kb_pending(limit, scope="kept")` also returns collected and kept articles
never delivered, merged with delivered ones by time, one per link, a delivered copy taking
precedence; each `KBPending` has `delivered`, and each `KBCitation` `region` and
`delivered`. `kb_pending_count` takes the same `scope`. `kb_sync_delivered` marks cited
articles delivered once they have been, returning how many; by default it does nothing.
`record_kept` keeps articles for the knowledge base only, skipping links already kept,
collected or delivered; by default it raises `NotImplementedError` naming the store.
`KBMention.kind` is one of `MENTION_KINDS`: `organisation`, `theme`, `topic`, `place`.
`kb_article_texts` also returns, for an article collected or kept but never delivered, its
summary or, without one, its feed snippet.

<!-- AMENDED: AMEND-2026-12-01-02 -->
`kb_article_texts` returns `{link: (summary, reason)}` from the latest delivery of each given
link still in history; a pruned or unknown link is absent. Unlike the methods above, its
default returns an empty dict rather than raising, so a store without it still answers
questions, from the knowledge-base statements alone.

<!-- AMENDED: AMEND-2026-12-03-03 -->
`supports_collection` returns `False` unless overridden, and the other collection methods
raise `NotImplementedError` naming the store, so a store written before them keeps working
and any schedule but `daily` <!-- AMENDED: AMEND-2026-12-30-02 --> can refuse it before fetching. `collected_since(start)`
returns the articles collected after `start` and never delivered, one per link, highest score
first, then earliest collected, then by link. `collected_between` returns everything collected
in `[start, end)`, delivered or not. `last_delivery_at` is the latest delivery, empty or not,
or `None`; `record_delivery` and `record_empty_delivery` both add to it. Times default to now
and are compared in UTC.

<!-- AMENDED: AMEND-2026-12-25-01 -->
`supports_impact` returns `False` unless overridden, and the impact methods raise
`NotImplementedError` naming the store, so a store written before them keeps working and a
configuration with stakes can refuse it before fetching. `record_impacts` records a run's
impacts and checks in one transaction and returns the impacts with their ids; a check
replaces an earlier one of the same link. `impacts_between` returns the newest first, and
`untold_impacts` the oldest first, without those that repeat an earlier impact.
`record_told` marks impacts told by `alert` or `digest` and records `articles` as delivered,
without adding to the delivery log; an impact already told keeps its first record, <!-- AMENDED: AMEND-2026-12-30-01 --> as does an
article already delivered. `record_impacts` turns the untold impact named by a new one's
`replaces` into a report of it.
`told_since` counts them. `checks_between` takes one of `CHECK_OUTCOMES`: `impact`, `aside`,
`pending`. `pending_checks` returns each waiting article whole. <!-- AMENDED: AMEND-2026-12-25-05 --> One recorded as
`pending` again keeps the time it was first, so that a run can stop trying it.
`remember_scored` and `scored_links` remember nothing by default, so a store without them
scores an article again, as before. `Impact`, `ImpactCheck`, `Coverage` and `SourceCheck`
live in `dailyscout.models`.

Remembers what has been delivered (ADR-0011). `open()` and `record_delivery()` raise
`StoreError`, naming the store; the read methods let the backend's own errors (for SQLite,
`sqlite3.Error`) propagate. Sole implementation: `SQLiteArticleStore`.

## 4. Delivery Payload Contracts

Rendered output is part of the observable contract; Slack and Teams are pinned by syrupy
snapshots (`tests/__snapshots__/*.ambr`, five scenarios each, frozen clock
`2026-01-01 12:00:00`). Google Chat and Email digests have **no snapshot coverage**.
<!-- AMENDED: AMEND-2026-12-27-03 --> A briefing is pinned on all four: an alert, a digest with impacts, a
quiet note, and hostile text in every field.

<!-- AMENDED: AMEND-2026-11-29-03 -->
Every adapter emits the source URL of each article whose link is `http(s)` — Slack
`<link|Read more →>`, Teams a title `TextRun` whose `selectAction` is `Action.OpenUrl`, Google
Chat `<link|title>`, Email a bare URL in the plain-text part plus an escaped `<a href>` in the
HTML part. A link with any other scheme is never made clickable (in the email HTML part it
becomes `#`). This is what makes constitution **C12** hold, and a change that dropped web
links would breach it. Untrusted text in every payload is escaped for its platform
(technical-spec §2.5, ADR-0019).

<!-- AMENDED: AMEND-2026-11-27-14 -->
Articles are partitioned into `Tech` and `Business`; any other category, including `None`,
is rendered in a final *Other* section, so every article passed to `format_message` appears
in the message.

## 5. Compatibility Notes

<!-- AMENDED: AMEND-2026-12-30-09 -->
<!-- AMENDED: AMEND-2026-12-30-05 -->
<!-- AMENDED: AMEND-2026-12-30-03 -->
<!-- AMENDED: AMEND-2026-12-29-02 -->
<!-- AMENDED: AMEND-2026-12-27-02 -->
<!-- AMENDED: AMEND-2026-12-18-03 -->
<!-- AMENDED: AMEND-2026-12-18-02 -->
<!-- AMENDED: AMEND-2026-12-09-01 -->
<!-- AMENDED: AMEND-2026-12-06-01 -->
<!-- AMENDED: AMEND-2026-12-01-07 -->
<!-- AMENDED: AMEND-2026-11-27-08 -->
<!-- AMENDED: AMEND-2026-11-29-01 -->
**From 0.5.0, the CLI (§1), the configuration schema (§2) and the adapter interfaces (§3)
follow Semantic Versioning** under its 0.x convention, where the minor version acts as the
major (ADR-0018):

- A patch release never breaks them.
- A minor release may, and every such break is a `**BREAKING:**` entry in `CHANGELOG.md`
  saying what to do. Where a replacement exists, the old form is deprecated first and keeps
  working, with a warning, for at least one minor release.
- From 1.0, a break needs a major version.

Covered: command names, options and exit codes; configuration key names, types, accepted
values and defaults; the four base classes, the registration functions and the entry-point
group names; the MCP server's tool names, arguments and result fields (§1). Not covered: log text, prompt wording and the layout of delivered and reported
messages. Releases before 0.5.0 carry no guarantee.

`user_context` is the only deprecated key (§2). The package version is single-sourced from
`dailyscout.__version__`, currently `0.9.2`; 0.5.0 was the first release under this rule.

## 6. Revision History

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-09-07 | Initial brownfield baseline for v0.4.0. |
| 1.79 | 2026-12-30 | AMEND-2026-12-30-09: §5 — the package version is 0.9.2. |
| 1.78 | 2026-12-30 | AMEND-2026-12-30-05: §5 — the package version is 0.9.1. |
| 1.77 | 2026-12-30 | AMEND-2026-12-30-03: §5 — the package version is 0.9.0. |
| 1.76 | 2026-12-30 | AMEND-2026-12-30-02: §3.1, §3.5 — wording corrected in the CHANGE-0018 audit. |
| 1.75 | 2026-12-30 | AMEND-2026-12-30-01: §1, §3.5 — `other_reports`; an article delivered before keeps its record (#632). |
| 1.74 | 2026-12-29 | AMEND-2026-12-29-10: (CHANGE-0018): §1 — the MCP `impact` tool. |
| 1.73 | 2026-12-29 | AMEND-2026-12-29-08: (CHANGE-0018): §1 — `dailyscout impact`. |
| 1.72 | 2026-12-29 | AMEND-2026-12-29-07: (CHANGE-0018): §1 — exit codes and the dry run with stakes; §2 — `quiet_note`. |
| 1.71 | 2026-12-29 | AMEND-2026-12-29-06: (CHANGE-0018): §3.1 — `checks`. |
| 1.70 | 2026-12-29 | AMEND-2026-12-29-04: (CHANGE-0018): §2 — `once-daily` and `delivery_hour`. |
| 1.69 | 2026-12-29 | AMEND-2026-12-29-03: (CHANGE-0018): §1 — what a dry run says of impacts and alerts; §2 — `alerts`. |
| 1.68 | 2026-12-29 | AMEND-2026-12-29-02: §5 — the package version is 0.8.3. |
| 1.67 | 2026-12-29 | AMEND-2026-12-29-01: §2 — `model` defaults to the provider's own current model. |
| 1.66 | 2026-12-27 | AMEND-2026-12-27-03: (CHANGE-0018): §3.3, §4 — `supports_briefing` and `format_briefing`. |
| 1.65 | 2026-12-27 | AMEND-2026-12-27-02: §5 — the package version is 0.8.2. |
| 1.64 | 2026-12-25 | AMEND-2026-12-25-04: (CHANGE-0018): §3.2 — `assess_impact`. |
| 1.63 | 2026-12-25 | AMEND-2026-12-25-03: (CHANGE-0018): §3.2 — `NewsArticle.stakes` set while scoring. |
| 1.62 | 2026-12-25 | AMEND-2026-12-25-02: (CHANGE-0018): §2 — `stakes` and `impact_max_per_run`. |
| 1.61 | 2026-12-25 | AMEND-2026-12-25-01: (CHANGE-0018): §3.5 — the store's impact and scored-link methods. |
| 1.60 | 2026-12-18 | AMEND-2026-12-18-03: §5 — the package version is 0.8.1. |
| 1.59 | 2026-12-18 | AMEND-2026-12-18-02: §5 — the package version is 0.8.0. |
| 1.58 | 2026-12-17 | AMEND-2026-12-17-10: (CHANGE-0017): §2 adds `feed_collections`. |
| 1.57 | 2026-12-17 | AMEND-2026-12-17-08: (CHANGE-0017): §1, §3.2 — sections, suggestions, figures; `kb ask --format`. |
| 1.56 | 2026-12-17 | AMEND-2026-12-17-07: (CHANGE-0017): §1, §2 — figures; `kb_ask_max_articles` defaults to 30. |
| 1.55 | 2026-12-17 | AMEND-2026-12-17-06: (CHANGE-0017): §1, §2, §3.2 — `kb_ask_plan` and `plan_question`. |
| 1.54 | 2026-12-17 | AMEND-2026-12-17-05: (CHANGE-0017): §1 adds `kb trends` and the MCP `trends` tool. |
| 1.53 | 2026-12-17 | AMEND-2026-12-17-03: (CHANGE-0017): §2 adds `kb_scope`. |
| 1.52 | 2026-12-17 | AMEND-2026-12-17-02: (CHANGE-0017): §3.2 — `ArticleMentions.topics` and `places`. |
| 1.51 | 2026-12-17 | AMEND-2026-12-17-01: (CHANGE-0017): §3.5 — `record_kept`, `kb_sync_delivered`, `kb_pending` scope, topics and places. |
| 1.50 | 2026-12-14 | AMEND-2026-12-14-01: §5 — the package version is 0.7.0. |
| 1.49 | 2026-12-12 | AMEND-2026-12-12-04: (CHANGE-0016): §2 names the `papers` source. |
| 1.48 | 2026-12-12 | AMEND-2026-12-12-03: (CHANGE-0016): §2 adds `papers`. |
| 1.47 | 2026-12-12 | AMEND-2026-12-12-01: §5 — the package version is 0.6.2. |
| 1.46 | 2026-12-11 | AMEND-2026-12-11-01: §5 — the package version is 0.6.1. |
| 1.45 | 2026-12-10 | AMEND-2026-12-10-04: §5 — the package version is 0.6.0. |
| 1.44 | 2026-12-09 | AMEND-2026-12-09-03: §1 — `dailyscout prices suggest` (CHANGE-0014). |
| 1.43 | 2026-12-09 | AMEND-2026-12-09-01: §5 — the package version is 0.5.1. |
| 1.42 | 2026-12-06 | AMEND-2026-12-06-01: §5 — the package version is 0.5.0, the first release under ADR-0018. |
| 1.41 | 2026-12-04 | AMEND-2026-12-04-18: (CHANGE-0013): §1, `discover` looks up X accounts. |
| 1.40 | 2026-12-04 | AMEND-2026-12-04-17: (CHANGE-0013): §2 and §3.1 name the `x` source. |
| 1.39 | 2026-12-04 | AMEND-2026-12-04-16: (CHANGE-0013): §3.1 adds `usage`, `set_budget`, `parts`; §3.5 adds `record_source_usage`. |
| 1.38 | 2026-12-04 | AMEND-2026-12-04-15: (CHANGE-0013): §2 adds `x` and `prices.sources`. |
| 1.37 | 2026-12-04 | AMEND-2026-12-04-13: (CHANGE-0012): §1 adds `dailyscout discover`. |
| 1.36 | 2026-12-04 | AMEND-2026-12-04-11: (CHANGE-0012): §3.2 adds `describe_video`. |
| 1.35 | 2026-12-04 | AMEND-2026-12-04-10: (CHANGE-0012): §2 adds the three YouTube keys. |
| 1.34 | 2026-12-04 | AMEND-2026-12-04-08: (CHANGE-0012): §1, `report --with-text`. |
| 1.33 | 2026-12-04 | AMEND-2026-12-04-07: (CHANGE-0012): §2, `retention_days` defaults to 365. |
| 1.32 | 2026-12-04 | AMEND-2026-12-04-04: (CHANGE-0011): §1 adds `dailyscout cost`. |
| 1.31 | 2026-12-04 | AMEND-2026-12-04-03: (CHANGE-0011): §3.5 adds `record_usage`, `usage_between` and `UsageEntry`. |
| 1.30 | 2026-12-04 | AMEND-2026-12-04-01: (CHANGE-0011): §2 adds `prices`. |
| 1.29 | 2026-12-03 | AMEND-2026-12-03-07: (CHANGE-0010): §1, `report` lists collected articles. |
| 1.28 | 2026-12-03 | AMEND-2026-12-03-06: (CHANGE-0010): §1, `check` shows the schedule and the next delivery. |
| 1.27 | 2026-12-03 | AMEND-2026-12-03-04: (CHANGE-0010): §3.3 adds `format_period_message`. |
| 1.26 | 2026-12-03 | AMEND-2026-12-03-03: (CHANGE-0010): §3.5 adds the seven collection methods. |
| 1.25 | 2026-12-03 | AMEND-2026-12-03-01: (CHANGE-0010): §2 adds the four schedule settings. |
| 1.24 | 2026-12-01 | AMEND-2026-12-01-07: (CHANGE-0009): §1 adds `dailyscout kb serve` and its MCP tools; §5 covers them. |
| 1.23 | 2026-12-01 | AMEND-2026-12-01-05: (CHANGE-0009): §1 adds `dailyscout kb ask`. |
| 1.22 | 2026-12-01 | AMEND-2026-12-01-04: (CHANGE-0009): §3.2 adds `answer_question`, `KBAnswer` and `AnswerSentence`. |
| 1.21 | 2026-12-01 | AMEND-2026-12-01-02: (CHANGE-0009): §3.5 adds `kb_article_texts`. |
| 1.20 | 2026-12-01 | AMEND-2026-12-01-01: (CHANGE-0009): §2 adds `kb_ask_max_articles`. |
| 1.19 | 2026-11-30 | AMEND-2026-11-30-06: (CHANGE-0008): §1, config resolution names `kb build`. |
| 1.18 | 2026-11-30 | AMEND-2026-11-30-05: (CHANGE-0008): §1 adds `dailyscout kb build`. |
| 1.17 | 2026-11-30 | AMEND-2026-11-30-04: (CHANGE-0008): §3.5 — snapshot citations carry their build id. |
| 1.16 | 2026-11-30 | AMEND-2026-11-30-03: (CHANGE-0008): §3.2 adds `extract_mentions` and `ArticleMentions`. |
| 1.15 | 2026-11-30 | AMEND-2026-11-30-02: (CHANGE-0008): §3.5 adds the four `kb_*` store methods. |
| 1.14 | 2026-11-30 | AMEND-2026-11-30-01: (CHANGE-0008): §2 adds `kb_path`, `kb_min_mentions` and `kb_max_articles_per_build`. |
| 1.13 | 2026-11-29 | AMEND-2026-11-29-05: §3.2 — `LLMAdapter.usage()` and `_record_usage()` (ADR-0020). |
| 1.12 | 2026-11-29 | AMEND-2026-11-29-03: §4 — Teams links via `Action.OpenUrl`; only http(s) links are emitted; payload text is escaped (ADR-0019). |
| 1.11 | 2026-11-29 | AMEND-2026-11-29-01: §5 — the CLI, configuration schema and adapter interfaces follow SemVer from 0.5.0 (ADR-0018). |
| 1.10 | 2026-11-28 | AMEND-2026-11-28-09 (CHANGE-0007): §2 adds `fetch_article_text` and `article_text_max_chars`. |
| 1.9 | 2026-11-28 | AMEND-2026-11-28-06 (CHANGE-0006): §3.4, a `source` list resolves to a `CombinedSource`. |
| 1.8 | 2026-11-28 | AMEND-2026-11-28-05 (CHANGE-0006): §1 and §2, `source` accepts a list of names. |
| 1.7 | 2026-11-28 | AMEND-2026-11-28-03 (CHANGE-0005): §2 lists `hackernews` as a built-in source. |
| 1.6 | 2026-11-28 | AMEND-2026-11-28-02 (CHANGE-0005): §2 adds `hn_min_points` and `hn_max_stories`. |
| 1.5 | 2026-11-27 | AMEND-2026-11-27-08: accuracy pass — §1 config resolution, exit codes, `check`, `report`; §2 validation and `store`; §3 adds `ArticleStore` and `from_env()`; §4–§5 corrected. |
| 1.4 | 2026-11-27 | CHANGE-0004: adds `profile`; deprecates `user_context`. |
| 1.3 | 2026-09-16 | CHANGE-0003: documents `check` and `report`, neither of which delivers. |
| 1.2 | 2026-09-16 | CHANGE-0002: adds `store`, `store_path` and `retention_days`. |
| 1.1 | 2026-09-12 | CHANGE-0001 folded in: §3.4 documents the registry that now exists, §2 adds `source`/`feed_path` and records that unknown names raise. |

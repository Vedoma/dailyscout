# Milestones: Daily Scout

**Spec Version:** 1.145 | **Last Updated:** 2026-12-30
**Tech Spec Reference:** [docs/spec/technical-spec.md](../spec/technical-spec.md)
**PRD Reference:** [docs/product/prd.md](../product/prd.md)
**Total Timeline:** not fixed — this is a sequence, not a schedule

> **Brownfield.** v0.4.0 already ships the fetch → filter → summarise → deliver pipeline, so
> there is no bootstrap milestone. M0 is the foundation the *next* work needs, not the
> foundation of the product.
>
> Each milestone is delivered as one or more `CHANGE-NNNN` deltas that fold into the living
> spec on delivery (C3). Milestones are ordered by dependency, and each ships standalone
> user value — none is a refactor whose payoff is purely internal.

## Milestone Summary Table

| Milestone | Name | Spec Sections | Deliverable | Exit Criteria | Target Date |
| --- | --- | --- | --- | --- | --- |
| M0 | Extensibility and honest failure | §2.2, §2.3, §2.4, §3.4 | Adapter registry, config validation | A third party adds an adapter without editing core; misconfiguration fails loudly | — |
| M1 | Memory | §4, §9.1 | Article store, cross-run dedup, retention | Two overlapping runs never repeat an article; history is queryable | — |
| M2 | Period reports | §2.6, §4 | Reporting over a stored window | A report covers an arbitrary past window without re-fetching | — |
| M3 | Reader context | §2.4 | Stated situation drives scoring and framing | The same articles produce different output for different stated contexts | — |
| M4 | Breadth and depth | §2.2, §2.3, §2.4 | More source types, combined in one run; optional full-article text | A run draws on several source types; with fetching on, summaries come from article text rather than a teaser | — |
| M5 | Knowledge base | §2.1, §2.2, §2.4, §4, §5 | `dailyscout kb build`: delivered history rendered to linked Markdown pages | After a month of runs, recurring and watched organisations, the reader's interests and each month have pages whose every statement links its article; a rebuild is free and identical | — |
| M6 | Asking the knowledge base | §2.1, §2.2, §2.4, §5 | `dailyscout kb ask` and `dailyscout kb serve`, an MCP server | A question is answered in one bounded call, every sentence citing an article the model was given; a question matching nothing costs nothing; the MCP server changes nothing and reads no file a client names | — |
| M7 | Collect continuously, deliver on a schedule, know the cost | §2.1, §2.2, §2.3, §2.6, §4, §6 | `delivery_schedule`; collected articles; `dailyscout cost` | With a weekly or monthly schedule, every run collects and the first run on or after the delivery day delivers the period, losing nothing to a missed run or a failed delivery; every run states its cost from the reader's prices, and a period's cost is shown | — |
| M8 | Substack, YouTube and blogs | §2.1, §2.2, §2.3, §2.4, §2.7, §4, §5 | Feed text kept; Substack login; YouTube video analysis; `dailyscout discover` | A Substack post, a blog post and a YouTube video are read from their feeds with their text; paid Substack posts are read in full with the reader's login, sent to Substack only; relevant videos are watched by a Gemini model within a per-run bound; a page's feed is found from its address; text is kept for a year and readable in a report | — |
| M9 | X | §2.1, §2.2, §2.3, §4, §5, §6 | The `x` source with per-run and monthly bounds | Followed accounts' posts arrive through X's official API with full text and a link; reads are bounded per run and by a monthly budget computed from the ledger and the reader's prices; what X cost is logged and kept; a failure of X never stops the run; an account is looked up once, by `discover` | — |
| M10 | Suggested prices | §2.1, §6 | `dailyscout prices suggest` | The configured models get a prices block from a community list, with its source and time, ready to paste; models the list does not know are named, differing prices shown; nothing is written, and runs still fetch no prices | — |
| M11 | Research papers | §2.2, §2.3, §5, §8 | The `papers` source over a shipped catalog of disciplines | The new papers of the disciplines the reader picks arrive from arXiv, HAL and Crossref with their abstract and a link, revised papers excluded; reading is bounded per run and shared between catalogs; each catalog is read within its limits; a failing catalog never stops the run | — |

After M4 the brief describes an accumulating knowledge base, framed in
[`brief-knowledge-base.md`](../product/brief-knowledge-base.md) (accepted 2026-11-30) and
designed in ADR-0023. M5 builds it. M6 asks it questions, from the CLI and over MCP, as the
brief's answer to question 6 decided; ADR-0024 designs it.

After M6 the direction is
[`brief-social-sources.md`](../product/brief-social-sources.md) (accepted 2026-12-03): read
the sources where the reader's market talks, collect continuously, deliver on the reader's
schedule, keep the full text and show the cost. M7 changes the rhythm and makes cost visible
(ADR-0025, ADR-0026); every source after it feeds that collection. M8 adds Substack, YouTube
and blogs (ADR-0027) and M9 adds X (ADR-0028); each is decomposed when it is next.

## Milestone 0 — Extensibility and honest failure

**Spec sections:** §2.2 (Configuration), §2.3 (Source adapter), §2.4 (LLM adapters), §3.4 (Registration)
**Depends on:** ADR-0010 (accepted)
**Exit criteria:** an adapter shipped in a separate package is selectable by name; an
unrecognised adapter name or malformed config fails before any network call, naming what is
wrong; no `if/elif` dispatch remains in `pipeline.py`.

### Deliverables

- [x] Registry with lazy built-in registration and entry-point discovery (ADR-0010)
- [x] LLM, delivery and source adapters resolved through it
- [x] Source selectable by config for the first time
- [x] Typed configuration with validation, and a command to check a config file
- [x] Unknown-name failures that list the valid options

**Why first:** every later milestone adds a component that must be selectable and
configurable. Doing this after M1 would mean building the store against dispatch code that
is about to be deleted. It also closes the oldest open issues in the tracker (#62–#67).

## Milestone 1 — Memory

**Spec sections:** §4 (Data Model), §9.1
**Depends on:** M0
**Exit criteria:** an article delivered once is not delivered again in a later overlapping
run; a run's articles, scores and summaries persist; stored data older than the retention
bound is pruned automatically; the store's location and retention are configurable.

### Deliverables

- [x] Acceptance scenarios for memory behaviour, authored **before** implementation (C10)
- [x] Storage decision recorded as an ADR — engine, schema, and the interface that keeps it swappable
- [x] Article store persisting each run
- [x] Cross-run deduplication replacing today's per-invocation sets
- [x] Retention with automatic pruning, defaulting to 90 days
- [x] Revision of `@AC-digest-8`, which currently pins cross-run repetition as accepted

**Why it is the pivot:** without persistence, no report can span a period and nothing
accumulates. Everything after this milestone reads what it writes.

## Milestone 2 — Period reports

**Spec sections:** §2.6 (Orchestration), §4
**Depends on:** M1
**Exit criteria:** a report over an arbitrary past window is produced from stored data with
no re-fetching; the same window over unchanged data produces the same report; producing one
never mutates stored articles.

### Deliverables

- [x] Acceptance scenarios for reporting, authored before implementation
- [x] A reporting mode distinct from the daily digest
- [x] Window selection over stored data
- [x] Long-form rendering — existing formatters are tuned for short posts

## Milestone 3 — Reader context

**Spec sections:** §2.4 (LLM adapters)
**Depends on:** M0; benefits from M1 but does not require it
**Exit criteria:** a user-supplied description of their situation demonstrably changes which
articles survive filtering and how they are framed; the description is versioned with the
configuration so an output change can be traced to a context change.

### Deliverables

- [x] Acceptance scenarios for context-driven relevance
- [x] A structured, persistent description of the reader's situation, replacing today's loose `user_context`
- [x] Scoring and framing that consume it
- [x] A decision on whether selection reasoning is surfaced in delivered output

**Measured by** ADR-0021's opt-in evaluation (PRD Objective 3): M3's success can be claimed
once `scripts/eval_relevance.py` meets its target against a real model, with labels the owner
has reviewed.

## Milestone 4 — Breadth and depth

**Spec sections:** §2.2 (Configuration), §2.3 (Source adapter), §2.4 (LLM adapters)
**Depends on:** M0 (the registry is what makes a new source a small change); M1 for
cross-run deduplication of sources that resurface the same story
**Exit criteria:** one run can draw on several source types — the built-in RSS and Hacker
News, and any installed third-party source — with each article still carrying its source
link (C12); with article fetching enabled, the
model summarises the digest's articles from their text rather than the feed's teaser (ADR-0017
keeps scoring on the teaser, to bound cost), and a page that cannot or may not be fetched
falls back to the teaser instead of failing the run. **Met** — CHANGE-0005, -0006, -0007.

### Deliverables

- [x] A Hacker News source adapter
- [x] Several sources combined in one run
- [ ] ~~A Reddit source adapter~~ — dropped: Reddit's API is approval-gated (ADR-0016)
- [x] Optional full-article text for summaries (ADR-0017: read after scoring, for the digest's articles)

**Why now:** M0–M3 made sources pluggable and gave articles somewhere to accumulate, but
every digest is still built from one source type and judged on a 500-character teaser — the
limitation §2.4 records. Breadth comes first because it is small and each source ships
standalone value; depth follows because it costs network calls, tokens and politeness
decisions that deserve their own ADR.

**Ordering within M4.** The Hacker News adapter lands first and is selectable on its own
(`source: "hackernews"`). Combining sources is a change to the `source` contract and gets its
own ADR. Reddit was to follow it, but its Data API refuses unauthenticated access and gates
new apps behind Reddit's approval, so it is dropped rather than shipped unusable (ADR-0016).
Article fetching is last and independent of the rest.

## Milestone 5 — Knowledge base

**Spec sections:** §2.1 (CLI), §2.2 (Configuration), §2.4 (LLM adapters), §4 (Data model),
§5 (Security)
**Depends on:** M1 (the store it is built from), M3 (profile `interests` and `watch` shape
its pages), ADR-0019 (untrusted content), ADR-0020 (usage reporting)
**Exit criteria:** after a month of daily runs, `dailyscout kb build` produces plain Markdown
pages: one per organisation cited by at least `kb_min_mentions` articles or on the reader's
`watch` list, one per matched profile interest, and one per month. Every statement links its
article, including after that article's history is pruned. A rebuild with nothing new calls
no model and writes identical files, and no file the build did not create is ever
overwritten. **Met in code and tests** — CHANGE-0008 (#280 … #293). Every criterion is
exercised end to end against a real store with a stand-in model; none has yet been observed
over a month of live runs.

### Deliverables

- [x] Knowledge-base settings, validated
- [x] Store schema v2: extractions and citations that outlive pruning
- [x] `extract_mentions` on the LLM adapters, validated per ADR-0019
- [x] Deterministic rendering: organisation, theme and month pages, index, change log
- [x] `dailyscout kb build`: extraction bounded per build, ownership guard, usage reported
- [x] Documentation

**Why now:** M1–M4 made Daily Scout remember; nothing yet connects what it remembers. The
brief's value proposition — "accumulates a durable picture over time" — is unmet until it
does.

**Ordering within M5.** Settings and the store come first and are independent of each other;
extraction needs the settings, rendering needs the store, and the command joins them.

## Milestone 6 — Asking the knowledge base

**Spec sections:** §2.1 (CLI), §2.2 (Configuration), §2.4 (LLM adapters), §5 (Security), and
the knowledge-base section
**Depends on:** M5 (the records it reads), ADR-0019 (untrusted content), ADR-0020 (usage
reporting)
**Exit criteria:** `dailyscout kb ask QUESTION` and the MCP server's `ask` tool answer from at
most `kb_ask_max_articles` stored articles in one model call. Every sentence shown cites an
article the model was given, and a question sharing no word with the history costs no call.
The MCP server's `search` and `read_page` call no model, and no tool writes anything or reads
a file a client names. Answer quality is not claimed: measuring it needs a labelled
evaluation like ADR-0021's. **Met in code and tests** — CHANGE-0009 (#302 … #317). Every
criterion is exercised end to end against a real store and build with a stand-in model, and
the server through the MCP SDK's own client in process; it was also run once by hand as a
real stdio subprocess. No answer has yet been produced by a real provider.

### Deliverables

- [x] `kb_ask_max_articles`, validated
- [x] Stored summaries and reasons readable by link
- [x] Deterministic selection of the articles for a question
- [x] `answer_question` on the LLM adapters, validated per ADR-0019
- [x] `dailyscout kb ask`
- [x] The optional `mcp` extra
- [x] `dailyscout kb serve`: `search`, `read_page`, `ask`
- [x] Documentation

**Why now:** M5 organised the history, but the reader still has to read the pages to learn
anything. The brief's outcome 5 — questions get grounded answers — is the remaining promise.

**Ordering within M6.** The setting, the store method, the answer call and the extra are
independent. Selection needs the store method; `kb ask` joins selection and the answer; the
server wraps what `kb ask` does.

## Milestone 7 — Collect continuously, deliver on a schedule, know the cost

**Spec sections:** §2.1 (CLI), §2.2 (Configuration), §2.3 (Delivery), §2.6 (Orchestration),
§4 (Data Model), §6 (Non-functional: cost)
**Depends on:** M1 (the store), M2 (reports), ADR-0020 (usage reporting)
**Exit criteria:** with `delivery_schedule` absent or `daily`, a run behaves exactly as
before. With `weekly` or `monthly`, every run collects up to `collect_max_per_run` relevant
articles, and the first run on or after the scheduled day delivers the period's
`top_n_stories` best, titled with the period. A missed run delays the delivery without
skipping it; a failed delivery keeps the period; a period report includes everything
collected. Every run, `kb build` and `kb ask` log their cost from `prices`, naming any
unpriced model; `dailyscout cost` shows a period's total, per model and per command, and a
30-day projection. **Met in code and tests** — CHANGE-0010 (#333 … #350) and CHANGE-0011
(#351 … #360). Each criterion is exercised against a real SQLite store with stand-in
sources, models and delivery, and the schedule arithmetic across month and year ends. No
scheduled delivery has yet run for a real week or month, and no cost has been checked
against a provider's bill.

### Deliverables

- [x] The schedule settings and their arithmetic
- [x] Collected articles in the store (schema version 3)
- [x] Period titles on the delivery adapters
- [x] Collecting every run and delivering when due
- [x] `check` shows the next delivery; `report` covers collected articles
- [x] `prices`, validated; each run's cost logged
- [x] The usage ledger (schema version 4) and `dailyscout cost`
- [x] Documentation

**Why now:** every source the brief asks for would otherwise arrive into a daily digest the
reader wants to stop receiving, and the first paid source (X) needs cost to be visible
before it can be budgeted.

**Ordering within M7.** CHANGE-0010 (schedule) and CHANGE-0011 (cost) are independent until
the store: the schedule takes schema version 3, cost version 4. Within the schedule, the
settings, the arithmetic, the store and the period titles come before the pipeline; `check`
and `report` follow the store.

## Milestone 8 — Substack, YouTube and blogs

**Spec sections:** §2.1 (CLI), §2.2 (Configuration), §2.3 (Sources), §2.4 (LLM adapters),
§2.7 (Reporting), §4 (Data Model), §5 (Security)
**Depends on:** M7 (collection and the usage ledger), ADR-0017 (article text), ADR-0019
(untrusted content)
**Exit criteria:** every feed entry's own content becomes the article's text, capped, and
summaries use it. With `SUBSTACK_SID`, posts on `*.substack.com` that passed scoring are read
in full, the cookie reaching no other host, redirects included. With
`youtube_video_analysis`, at most `youtube_max_videos_per_run` relevant videos are watched by
`youtube_video_model`, a failure keeping the description. `dailyscout discover URL` prints a
page's feed entries and writes nothing. Delivered and collected articles keep their capped
text, `retention_days` defaults to 365, and `report --with-text` shows it. **Met in code and
tests** — CHANGE-0012 (#364 … #381). Each criterion is exercised offline, with real feed
documents parsed by feedparser and the Gemini request built from the SDK's real types.
`discover` and the feed parsing were also run against real pages and feeds: blogs and
newsletters were found, YouTube channel feeds parsed with their descriptions, and a YouTube
`@handle` met the EU consent page, as ADR-0027 expected. No video has been watched by a real
model, and no paid Substack post read with a real login.

### Deliverables

- [x] Feed content kept as article text
- [x] Stored text (schema version 5) and a one-year default retention
- [x] `report --with-text`
- [x] Paid Substack posts with the reader's login
- [x] The YouTube settings, and `describe_video` on the Gemini adapter
- [x] Watching relevant videos
- [x] `dailyscout discover`
- [x] Documentation

**Why now:** M7 made collection and its cost visible; these are the sources the reader asked
for first (the brief's answer 6), and all but X are free to read.

**Ordering within M8.** Feed text, the YouTube settings, `describe_video` and `discover` are
independent. Stored text comes after feed text, and `report --with-text` after stored text.
The Substack login builds on the article-text fetcher. Watching videos needs the settings and
`describe_video`.

## Milestone 9 — X

**Spec sections:** §2.1 (CLI), §2.2 (Configuration), §2.3 (Sources), §4 (Data Model), §5
(Security), §6 (Cost)
**Depends on:** M7 (the usage ledger and prices), M8 (`discover`), ADR-0015 (combined sources)
**Exit criteria:** with `x` in `source` and `X_BEARER_TOKEN` set, each followed account's
posts in the `hours_back` window arrive as articles with their full text, author and a link
to the post, replies and reposts excluded unless asked for. No more than
`x.max_posts_per_run` posts are read, nor more than what remains of `x.monthly_budget` at
`prices.sources.x.post_read`, computed from the usage ledger for the calendar month. Each
run logs and keeps the posts read and their cost; `dailyscout cost` lists sources beside
models. A failed or refused request ends X's part and the run goes on. Runs never look up a
handle; `discover https://x.com/<handle>` does it once. **Met in code and tests** —
CHANGE-0013 (#385 … #394). Every criterion is exercised offline against a recorder that
answers like X's API v2 and keeps every request, including that no budget is ever exceeded
and that no handle is looked up during a run. No request has been made to the real X API,
which needs a paid token.

### Deliverables

- [x] The `x` settings and source prices, validated
- [x] Source usage and budgets in the interface, the ledger (schema version 6) and `cost`
- [x] The X source
- [x] `discover` for X profiles
- [x] Documentation

**Why now:** X is where the reader most wants to stop looking (the brief's answer 6 puts it
after Substack and YouTube), and with M7's ledger and prices its spend can be bounded.

**Ordering within M9.** The settings come first; source usage and budgets build on the
ledger; the adapter on both; `discover` and the documentation last.

## Milestone 10 — Suggested prices

**Spec sections:** §2.1 (CLI), §6 (Cost)
**Depends on:** M7 (prices and `configured_models`)
**Exit criteria:** `dailyscout prices suggest` reads LiteLLM's community price list and
prints a `prices` block for the configured models the list prices under their provider,
naming the list and when it was read. A model the list does not know is named with no
suggestion; a configured price that differs is shown beside the list's; a long-context
tier is flagged. A list that cannot be read or parsed ends the command with exit 1 and no
suggestion. The configuration is never written, and no other command reads the list.
**Met in code and tests** — CHANGE-0014 (#420 … #423). Every criterion is exercised
offline against a list shaped like LiteLLM's, and a full run is shown to make no request
and never load the list's module. The command was also run against the live list: the
pasted block passes `dailyscout check` with every configured model priced.

### Deliverables

- [x] Reading the list and matching the configured models
- [x] `dailyscout prices suggest`
- [x] Documentation

**Why now:** ADR-0026 left the reader to look every price up, and with X priced too, setting
prices is the setup step most likely to be skipped. ADR-0029 removes the looking-up without
giving up the reader's choice.

**Ordering within M10.** Reading and matching first, the command on it, the documentation
last.

## Milestone 11 — Research papers

**Spec sections:** §2.2 (Configuration), §2.3 (Sources), §5 (Security), §8 (External
services)
**Depends on:** ADR-0015 (combined sources), ADR-0017 (article text)
**Exit criteria:** with `papers` in `source` and a list of disciplines, each paper those
disciplines' catalogs listed in the `hours_back` window arrives as an article with its
title, its abstract as text, its catalog's name and a link to its page; a revised paper is
not read again, and a paper listed late is read when it is listed. No more than
`papers.max_per_run` papers are returned, shared by turns between catalogs, and the log
says what was left out. arXiv, HAL and Crossref are read within their published limits,
and `contact_email` reaches Crossref only. A catalog that fails is named in the log and the
run goes on. `check` refuses no disciplines and an unknown one. **Met in code and tests**
— CHANGE-0016 (#505 … #515). Every criterion is exercised offline against feeds and
Crossref records shaped like the live ones, with an injected clock, so no test waits. The
real CLI was run against the live arXiv, HAL and Crossref with a mocked model and a local
webhook: papers from five catalogs arrived in one digest, summarised from their abstracts.
The run before the limits hit Crossref's 429; the run after did not. `contact_email` was
not sent live.

### Deliverables

- [x] The catalog of disciplines
- [x] The `papers` settings, validated
- [x] The `papers` source
- [x] The bound and the limits
- [x] Documentation

**Why now:** the owner asked for it on 2026-12-12, and the survey (#497–#501) found a
key-free route to an open catalog in every discipline it covered.

**Ordering within M11.** The catalog first, because the settings check ids against it; the
source on both; the bound and the limits on the source; the documentation last.

## Milestone 12 — Research assistant

**Spec sections:** §2.2 (Configuration), §2.3 (Sources), §2.4 (LLM adapters), §2.6
(Orchestration), §2.8 (Knowledge base), §4.3 (Article store)
**Depends on:** ADR-0023 and ADR-0024 (the knowledge base and asking it), ADR-0025
(collection)
**Exit criteria:** with `kb_scope: "kept"`, a daily run delivers the same digest and keeps
the relevant articles it left out, never delivering them; `kb build` extracts them, with
topics and places, and places map to areas by code. Topic and area pages render. `kb ask`
plans the question, selects recent articles and shares the slots between the areas asked
about, shows sections, figures counted by code, and suggestions that each cite articles
from the call. `kb trends` ranks what is rising without a model, and the MCP server offers
the same. `feed_collections` reads the three shipped collections, each feed checked.
**Met in code and tests** — CHANGE-0017 (#529 onwards). Every criterion is exercised offline;
the real CLI ran each slice through the real `anthropic` SDK against a local fake model
and webhook. End to end on 2026-12-18, a daily run read the three collections and two paper
disciplines live (241 articles, 60 papers), delivered 8 and kept 40; `kb build` extracted
all 48 into 8 topic and 3 area pages; `kb ask` answered both of the owner's example
questions with sections, figures counted by code and, for the second, a labelled
suggestion; `kb trends` ranked the rising topics. Answer quality with a real model is not
measured, as ADR-0032 records.

### Deliverables

- [x] Schema 7: kept articles, topics and places
- [x] `kb_scope`
- [x] Topics, places and areas in extraction
- [x] Topic and area pages
- [x] `kb trends` and the MCP `trends` tool
- [x] Question planning
- [x] Planned selection and figures
- [x] Sections and suggestions
- [x] Feed collections, and three of them
- [x] Documentation

**Why now:** the owner set this direction on 2026-12-17
(`docs/product/brief-research-assistant.md`).

**Ordering within M12.** The store first, because everything reads it; extraction before
pages, trends and planning, which need topics and places; selection before the answer,
which is given its figures. Collections are independent and run alongside.

## Milestone 13 — Impact on what the reader has at stake

**Spec sections:** §2.1 (CLI), §2.2 (Configuration), §2.3 (Sources), §2.4 (LLM adapters),
§2.5 (Delivery adapters), §2.6 (Orchestration), §2.8 (Knowledge base), §4.3 (Article store)
**Depends on:** ADR-0013 (the reader profile), ADR-0025 (scheduled delivery), ADR-0032 (the
planning call)
**Exit criteria:** a reader declares stakes, and a run judges the articles that may concern
them, below-threshold ones included, showing a direct impact only with a quote that code
found in the article. Such an impact is sent at once, at most `alerts.max_per_day` times in
24 hours, and is told once. 24 hourly runs on `once-daily` deliver one digest and score each
article once. Every digest ends with what was checked and what did not answer; a quiet period
says it was quiet, and a run that could not look says that instead. `dailyscout impact`, the
knowledge base and the MCP server answer what has affected a stake without a model. Without
stakes, prompts, calls, messages, store and exit codes are unchanged. **Met in code and
tests** — CHANGE-0018 (#603 onwards). Every criterion is exercised offline, the 24 hourly runs
with a simulated clock; the bundled feeds were read for real once, and 69 of 70 answered. No
real model has judged an impact yet, so how often it misses one is unknown
(`scripts/eval_impact.py` measures it), and no reader has lived with the alerts.

### Deliverables

- [x] Schema 8: impacts, coverage and scored links
- [x] `stakes`, marked while scoring
- [x] Judged impacts with checked quotes
- [x] Briefings on the four delivery platforms
- [x] Impacts in the digest, and alerts
- [x] `once-daily`, and articles scored once
- [x] Source checks, the coverage statement and the quiet note
- [x] `dailyscout impact`, stake pages, stake-aware `kb ask` and the MCP `impact` tool
- [x] An evaluation of impact judgements
- [x] Documentation

**Why now:** the owner set this direction on 2026-12-25 (`docs/product/brief-impact.md`).

**Ordering within M13.** The store and the setting first; marking and judging before the run
that joins them; impacts in the digest before alerts, which are the same impacts sent
sooner. Briefings, `once-daily` and source checks are independent and run alongside.

## Critical Path

```
M0 (registry + config) ──▶ M1 (memory) ──▶ M2 (reports)
                       ├─▶ M3 (context)
                       └─▶ M4 (breadth and depth)
M1 + M3 ──────────────────────▶ M5 (knowledge base) ──▶ M6 (asking)
M1 + M2 ──────────────────────▶ M7 (schedule + cost) ──▶ M8 (Substack, YouTube, blogs) ──▶ M9 (X)
                                M7 ──▶ M10 (suggested prices)
M4 (combined sources, article text) ──▶ M11 (research papers)
M5 + M6 + M7 ─────────────────▶ M12 (research assistant)
M3 + M7 + M12 ────────────────▶ M13 (impact)
```

M3 depends only on M0, so it can run in parallel with M1 if there is capacity. M2 is the only
milestone with a hard upstream dependency on M1.

## Risk Register

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Storage choice proves wrong later | High — migrating a live store is expensive | Record the decision as an ADR and keep the store behind an interface from the first commit |
| The registry breaks optional extras | High — a wrong move here breaks installs without extras | ADR-0010's lazy registration exists for exactly this; a test must assert an unselected adapter's module is never imported |
| Unknown-name errors break existing configs | Medium — a typo that silently worked will now fail | Intended, but it is a breaking change and needs a changelog entry, not a quiet ship |
| Scope drift within the knowledge base | Medium — synthesis, asking, aliases and re-extraction all pull at it | ADR-0023 bounds M5 to extraction and deterministic rendering; ADR-0024 bounds M6 to lexical selection, one cited answer and three read-only MCP tools |
| An MCP client steered by stored text | Medium — another program's model reads third-party text the server returns | Results are framed as data in every tool description; the server itself can change nothing and read no file a client names |
| Knowledge-base cost on a large history | Medium — a first build over 90 days sends ~900 articles | `kb_max_articles_per_build` (default 300) spreads it; each build logs its usage and what is left |
| A third-party API changes or closes | Medium — a source silently returns nothing | Each source fails per-source and is logged, never aborting a run; Reddit's API terms are checked before its adapter is designed |
| Article fetching is impolite or costly | Medium — publishers block the tool; token cost rises | Off by default; `robots.txt` and a per-host bound decided in its ADR; teaser fallback |
| Growth of an unattended store | Low — bounded by retention | NFR-009 requires automatic pruning, tested |
| Collecting costs more than a daily digest | Medium — up to `collect_max_per_run` summaries per run instead of `top_n_stories` | Bounded by configuration and made visible by the cost report (ADR-0026) before any paid source arrives |
| Paid reads before relevance is known | Medium — every X post in the window costs money | `x.max_posts_per_run` and `x.monthly_budget` bound it; X's prepaid credits are a hard cap; the spend is logged and kept |
| A stated cost is wrong | Medium — a reader budgets on it | Prices come only from the reader's configuration; an unpriced model is named, never costed at zero; costs are recomputed from kept tokens, so a corrected price corrects history |
| Scoring cost from busy disciplines | Medium — arXiv's AI categories alone list hundreds of papers a day | `papers.max_per_run` (default 200) bounds what is scored, shared by turns between catalogs; the log says what was left out |
| A catalog moves or closes | Medium — a discipline silently returns nothing | Each catalog fails on its own and is named in the log; the catalog file is Daily Scout's to update, with a CHANGELOG entry |
| A suggested price is wrong | Medium — a reader pastes a third party's late or wrong figure | The suggestion names its source and time and asks the reader to check; only the provider's own entry matches; nothing is written for the reader |
| A suggestion read as advice | High — a reader acts on an inference as if a source said it | Suggestions are shown apart, labelled as Daily Scout's inference, each with the articles it rests on; one citing nothing is dropped; the guide says what they are not |
| Research answers cost more | Medium — a planning call per question, up to 30 articles, kept articles to extract | `kb_ask_plan`, `kb_ask_max_articles`, `collect_max_per_run` and `kb_max_articles_per_build` bound it; every call is in the usage ledger |
| Bundled feeds rot | Medium — a collection silently thins | Each dead feed is logged and skipped; the guide dates each collection's check; fixes ship in releases |
| A false alarm | High — the reader stops reading alerts | Only a direct impact with a quote found in the article interrupts, at most `alerts.max_per_day` times in 24 hours; the message says how many articles report it |
| A missed impact | High — the reader trusted the silence | Marking casts a wide net and ignores the score; near misses can be read; the evaluation reports misses; the statement says what was read, never that nothing else exists |
| Stakes reach a third party | Medium — they describe private plans | The guide says first that they go to the model provider and that their names are shown where messages arrive; they can live in a file outside the configuration; they are never logged |
| Hourly runs cost more | Medium — the same articles are read 24 times a day | Scored links are remembered; `impact_max_per_run` bounds judging; every call is in the usage ledger |

## Decisions Required Before Each Milestone

| Milestone | Decision | Status |
| --- | --- | --- |
| M0 | Registry and entry-point design | **Decided** — ADR-0010 |
| M1 | Storage engine, schema, retention mechanics | **Decided** — ADR-0011 |
| M2 | Report format and rendering for long-form output | **Decided** — ADR-0012 |
| M3 | Structure of the reader's stated situation — a public config contract | **Decided** — ADR-0013 |
| M3 | How relevance improvement is measured | **Decided** — ADR-0021 |
| M4 | Hacker News API, selection and configuration | **Decided** — ADR-0014 |
| M4 | How several sources combine in one run — a change to the `source` contract | **Decided** — ADR-0015 |
| M4 | Reddit API access and terms | **Decided** — ADR-0016: no built-in Reddit source |
| M4 | Article text extraction, politeness and its optional dependency | **Decided** — ADR-0017 |
| M5 | Knowledge-base format, storage and build operation — a public contract | **Decided** — ADR-0023 |
| M6 | How a question is answered, the CLI command and the MCP server — a public contract | **Decided** — ADR-0024 |
| M7 | When a delivery is due, what is collected and kept — a public contract | **Decided** — ADR-0025 |
| M7 | Where prices come from and how usage is kept | **Decided** — ADR-0026 |
| M8 | How Substack, YouTube and blogs are read, and how text is kept | **Decided** — ADR-0027 |
| M9 | The X API, its configuration and its budget | **Decided** — ADR-0028 |
| M10 | Where suggested prices come from, and what they may change | **Decided** — ADR-0029 |
| M11 | Which catalogs, how they are read and bounded — a public config contract | **Decided** — ADR-0030 |
| M12 | What the knowledge base learns from and keeps — a store and config contract | **Decided** — ADR-0031 |
| M12 | How research questions are answered, and trends counted — a CLI, adapter and MCP contract | **Decided** — ADR-0032 |
| M12 | Bundled feed collections — a public config contract | **Decided** — ADR-0033 |
| M13 | What the reader has at stake, and how an impact is judged and checked — a config, adapter and store contract | **Decided** — ADR-0034 |
| M13 | What interrupts, how often, and one digest from frequent runs — a config and delivery contract | **Decided** — ADR-0035 |
| M13 | What a run says about its coverage, and impact on request — a source, CLI and MCP contract | **Decided** — ADR-0036 |

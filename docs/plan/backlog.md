# Implementation Backlog: Daily Scout

**Spec Version:** 1.45 | **Last Updated:** 2026-11-30
**Milestones:** [docs/plan/milestones.md](./milestones.md)

> **Decomposed to the horizon that is real.** M0–M4 are broken into tasks below, each M4
> deliverable decomposed after its ADR; all are done. M5, the knowledge base, is decomposed
> after ADR-0023 (CHANGE-0008), and M6, asking it, after ADR-0024 (CHANGE-0009).
>
> Task IDs are sequential and never reused, including across `docs/changes/*/tasks.md`.
> The next free id is **TASK-054**. TASK-053 is defined in
> `docs/changes/CHANGE-0009-kb-asking/tasks.md`. TASK-044 is defined in
> `docs/changes/archive/CHANGE-0008-knowledge-base/tasks.md`. TASK-037 is defined in
> `docs/changes/archive/CHANGE-0007-article-text/tasks.md`. TASK-032 is defined in
> `docs/changes/archive/CHANGE-0006-combined-sources/tasks.md`. TASK-028 is defined in
> `docs/changes/archive/CHANGE-0005-hackernews-source/tasks.md`. TASK-024 is defined in
> `docs/changes/archive/CHANGE-0004-reader-profile/tasks.md`; TASK-019 in
> `docs/changes/archive/CHANGE-0003-period-reports/tasks.md`. TASK-015 is defined in
> `docs/changes/archive/CHANGE-0002-article-store/tasks.md`. TASK-014 is defined in
> `docs/changes/archive/CHANGE-0001-plugin-registry/tasks.md` (archived on delivery).
>
> Tasks map to existing GitHub issues where one exists; the issue is the tracking surface,
> this file is the ordering and the acceptance bar.

---

## Milestone 0 — Extensibility and honest failure

### TASK-001: Add the plugin registry

| Field | Value |
|-------|-------|
| **Spec Reference** | §3.4 (Registration), ADR-0010 |
| **ADR Reference** | ADR-0010 |
| **Milestone** | 0 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | — |
| **Issue** | #62 |
| **Status** | Done |

**Context:** `pipeline.py` selects adapters through three hard-coded `if/elif` chains, so no
third party can add one without editing core. ADR-0010 records the design.

**Implementation Instructions:**
1. Add `src/dailyscout/plugins.py` with a `Registry` supporting lazy registration by import path.
2. Add entry-point discovery for the groups named in ADR-0010, resolved on first lookup.
3. Make a name collision between a plugin and a built-in an error, not a silent override.

**Acceptance Criteria:**
- [ ] A built-in registered lazily is importable by name, and its module is **not** imported until it is selected
- [ ] An adapter contributed by a separate installed package is resolvable by name
- [ ] An unknown name raises an error whose message lists the registered names
- [ ] A plugin whose name collides with a built-in raises rather than overriding it

**Do Not:** import adapter modules eagerly — that breaks optional extras, which is the whole
reason ADR-0002 was never implementable. Do not change any ABC method signature.

---

### TASK-002: Resolve LLM adapters through the registry

| Field | Value |
|-------|-------|
| **Spec Reference** | §2.4 (LLM adapters), §3.4 |
| **ADR Reference** | ADR-0010 |
| **Milestone** | 0 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-001 |
| **Issue** | #62 |
| **Status** | Done |

**Context:** `_build_llm_adapter` dispatches on `llm_provider` and knows each provider's
credential variable. Both responsibilities move.

**Implementation Instructions:**
1. Register the four built-in LLM adapters lazily.
2. Replace `_build_llm_adapter` with `create_llm(config)`.
3. Move each adapter's credential check into the adapter itself.

**Acceptance Criteria:**
- [ ] All four providers are selectable and behave as before
- [ ] An unrecognised `llm_provider` raises instead of silently selecting Claude
- [ ] Selecting Claude does not import the OpenAI, Gemini or LiteLLM SDKs
- [ ] A missing credential still fails before any fetch, with the variable named

**Do Not:** preserve the silent fallback to Claude. Removing it is intentional and is a
breaking change that needs a changelog entry.

---

### TASK-003: Resolve delivery adapters through the registry

| Field | Value |
|-------|-------|
| **Spec Reference** | §2.5 (Delivery adapters), §3.4 |
| **ADR Reference** | ADR-0010 |
| **Milestone** | 0 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-001 |
| **Issue** | #63 |
| **Status** | Done |

**Context:** Same pattern as TASK-002 for `delivery_platform`, which silently falls back to
Slack today.

**Implementation Instructions:**
1. Register the four delivery adapters lazily.
2. Replace `_build_delivery_adapter` with `create_delivery(config)`.
3. Make `EmailAdapter.from_env` fail consistently with the others rather than raising `KeyError`.

**Acceptance Criteria:**
- [ ] All four destinations are selectable and behave as before
- [ ] An unrecognised `delivery_platform` raises instead of silently selecting Slack
- [ ] A missing email variable produces the same class of failure as a missing webhook URL
- [ ] Existing delivery snapshots are unchanged

**Do Not:** alter any rendered payload — the snapshots must not need regenerating. This is a
wiring change.

---

### TASK-004: Make the source adapter selectable

| Field | Value |
|-------|-------|
| **Spec Reference** | §2.3 (Source adapter), §3.4 |
| **ADR Reference** | ADR-0010 |
| **Milestone** | 0 |
| **Priority** | P1 |
| **Effort** | M |
| **Blocked By** | TASK-001 |
| **Issue** | #64 |
| **Status** | Done |

**Context:** `pipeline.py` constructs `RSSSource()` directly. There is no factory and no
config key, so the source type cannot be chosen at all — the gap PRD US-002 names.

**Implementation Instructions:**
1. Register `RSSSource` and add `create_source(config)`.
2. Add a `source` config key defaulting to `"rss"`.
3. Expose the feed file path through configuration rather than leaving it constructor-only.

**Acceptance Criteria:**
- [ ] `source` selects the adapter, defaulting to `rss` when absent
- [ ] An unrecognised source name raises and lists valid names
- [ ] A custom feed path is settable from config
- [ ] Existing runs behave identically when `source` is not set

**Do Not:** add a second first-party source type here. The registry is the deliverable;
which adapter follows is left to demand (PRD §3.1).

---

### TASK-005: Remove dispatch from the pipeline

| Field | Value |
|-------|-------|
| **Spec Reference** | §2.6 (Orchestration), §3.4 |
| **ADR Reference** | ADR-0010 |
| **Milestone** | 0 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-002, TASK-003, TASK-004 |
| **Issue** | #65 |
| **Status** | Done |

**Context:** Once all three factories exist, roughly 90 lines of dispatch in `pipeline.py`
become dead. The module should no longer know any provider name.

**Acceptance Criteria:**
- [x] No adapter name appears as a string literal in `pipeline.py`
- [x] `main()` reads end to end as fetch, filter, summarise, deliver
- [x] ~~Existing end-to-end tests pass without modification~~ — **this criterion was wrong
  as written.** The e2e tests patch `_build_delivery_adapter`, the internal function this
  task deletes, so it could not be met by any correct implementation. Met in spirit: the
  patch targets moved to the factories and **no assertion changed**.
- [x] Coverage does not regress below the gate

**Do Not:** change pipeline behaviour, exit codes, or log messages while moving this code.

---

**Note (2026-09-12):** the third criterion assumed the e2e tests were coupled only to
`main()`'s behaviour. They are also coupled to its internals — they inject a stub by
patching a private function. Tests that patch private functions are pinned to
implementation shape, not behaviour, which is the fragility recorded in #143.

### TASK-006: Add typed configuration with validation

| Field | Value |
|-------|-------|
| **Spec Reference** | §2.2 (Configuration) |
| **ADR Reference** | N/A |
| **Milestone** | 0 |
| **Priority** | P1 |
| **Effort** | M |
| **Blocked By** | — |
| **Issue** | #66 |
| **Status** | Done |

**Context:** Config is a shallow dict merge with no validation. Unknown keys, wrong types and
out-of-range values are all accepted silently, including the underscore-prefixed
documentation keys in `config.example.json`.

**Implementation Instructions:**
1. Model the documented keys with types, defaults and ranges.
2. Validate before any adapter is constructed.
3. Decide explicitly whether unknown keys warn or fail, and record which.

**Acceptance Criteria:**
- [ ] Every key in the spec's configuration table has a declared type and default
- [ ] An out-of-range or wrongly typed value fails with the key named, before any network call
- [ ] Underscore-prefixed documentation keys no longer reach the runtime config
- [ ] Absent config still yields working defaults

**Do Not:** change any default value. This task makes the existing contract enforceable, it
does not renegotiate it.

---

### TASK-007: Add a config check command

| Field | Value |
|-------|-------|
| **Spec Reference** | §2.1 (CLI) |
| **ADR Reference** | N/A |
| **Milestone** | 0 |
| **Priority** | P2 |
| **Effort** | S |
| **Blocked By** | TASK-006 |
| **Issue** | #67 |
| **Status** | Done |

**Context:** A user cannot check a config without a full run that costs LLM calls.

**Acceptance Criteria:**
- [ ] A command validates a config file and reports problems without making a network call
- [ ] It exits non-zero on an invalid config and zero on a valid one
- [ ] It reports which credentials the resolved config will require
- [ ] It names every problem found, not just the first

**Do Not:** contact any provider or read any credential value — report which variables are
needed, never their contents.

---

## Milestone 1 — Memory

### TASK-008: Author acceptance scenarios for memory

| Field | Value |
|-------|-------|
| **Spec Reference** | §4 (Data Model), PRD §3.3 |
| **ADR Reference** | N/A |
| **Milestone** | 1 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | Done |

**Context:** C10 requires behaviour to be specified before it is built. This task exists as a
task so that ordering is structural rather than a matter of discipline — it must be closed
before TASK-010 opens.

**Implementation Instructions:**
1. Write scenarios for: an article not repeating across overlapping runs; history surviving a
   run; pruning at the retention bound.
2. Give each a stable `@AC-` id that later tasks cite.
3. Revise `@AC-digest-8`, which currently pins cross-run repetition as accepted behaviour.

**Acceptance Criteria:**
- [ ] New scenarios exist under `docs/spec/behavior/` carrying `@AC-` ids
- [ ] `@AC-digest-8` is revised, and the change is called out in review rather than slipped in
- [ ] Every scenario is a human-readable example, not a restatement of an implementation

**Do Not:** write these after the store exists, or derive them from the implementation. That
inverts C5 and C10 and makes the scenarios worthless as a check.

---

### TASK-009: Record the storage decision as an ADR

| Field | Value |
|-------|-------|
| **Spec Reference** | §4 (Data Model), §9.1 |
| **ADR Reference** | new |
| **Milestone** | 1 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | Done |

**Context:** Storage is the decision a new contributor would most want explained, and the
most expensive to reverse once data exists. The ADR-first rule applies.

**Implementation Instructions:**
1. Decide the engine, weighing dependency cost against query needs.
2. Define the schema and the retention mechanism.
3. Define the interface that keeps the backend replaceable.

**Acceptance Criteria:**
- [x] The ADR names the engine, the schema and the retention mechanism
- [x] It defines a store interface, so the engine is not welded to the pipeline
- [x] It states its enforcement mechanism in the Compliance section
- [x] It is referenced from §4 of the technical spec

**Do Not:** begin the implementation before this is accepted. Accepting an ADR is a
maintainer action.

---

### TASK-010: Persist each run's articles

| Field | Value |
|-------|-------|
| **Spec Reference** | §4 (Data Model) |
| **ADR Reference** | TASK-009 |
| **Milestone** | 1 |
| **Priority** | P0 |
| **Effort** | L |
| **Blocked By** | TASK-008, TASK-009 |
| **Status** | Done |

**Context:** Nothing survives a run today. This is the pivot the rest of the plan reads from.

**Acceptance Criteria:**
- [ ] Fetched articles, their scores and their summaries persist across runs
- [ ] The store is created on first use without a manual setup step
- [ ] The location is configurable and defaults somewhere sensible for a self-hoster
- [ ] A store failure fails the run loudly rather than silently degrading to statelessness

**Do Not:** let persistence become a hidden dependency of filtering or delivery. Those stages
keep working on lists in memory; the store is written alongside, not threaded through.

---

### TASK-011: Deduplicate across runs

| Field | Value |
|-------|-------|
| **Spec Reference** | §2.3 (Source adapter), §4 |
| **ADR Reference** | TASK-009 |
| **Milestone** | 1 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-010 |
| **Status** | Done |

**Context:** Deduplication is per-invocation, so overlapping windows re-deliver the same
article — pinned today as `@AC-digest-8` and contradicted by PRD US-006.

**Acceptance Criteria:**
- [ ] An article delivered in one run is not delivered again in a later overlapping run
- [ ] Within-run deduplication still holds, so `@AC-digest-7` continues to pass
- [ ] The revised `@AC-digest-8` from TASK-008 passes
- [ ] A first run on an empty store behaves exactly as today

**Do Not:** silently suppress an article that was fetched but never delivered — "seen" must
mean delivered, or the tool loses stories nobody ever read.

---

### TASK-012: Prune to the retention bound

| Field | Value |
|-------|-------|
| **Spec Reference** | §4, PRD NFR-009 |
| **ADR Reference** | TASK-009 |
| **Milestone** | 1 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-010 |
| **Status** | Done |

**Context:** A 90-day default means nothing unless something enforces it. An unattended
install must not grow without limit.

**Acceptance Criteria:**
- [ ] Records older than the bound are removed without user intervention
- [ ] The bound is configurable and defaults to 90 days
- [ ] Pruning cannot delete anything inside the bound
- [ ] A pruning failure does not abort an otherwise successful run

**Do Not:** prune on every run if that is expensive; prefer a cheap check. And never prune
before the run's own writes have committed.

---

### TASK-013: Ship a scheduled-run recipe

| Field | Value |
|-------|-------|
| **Spec Reference** | §2.1 (CLI), §9.1 |
| **ADR Reference** | N/A |
| **Milestone** | 1 |
| **Priority** | P2 |
| **Effort** | S |
| **Blocked By** | TASK-010 |
| **Status** | Done |

**Context:** Scheduling is documented as an example but nothing ships. With a store, a
scheduled run also has to keep its data between invocations — which is the part users get
wrong.

**Acceptance Criteria:**
- [ ] A working scheduled configuration ships, not merely a documentation snippet
- [ ] It persists the store between runs, and says how
- [ ] The documented approach works for a container deployment as well as a checkout
- [ ] Credentials come from the environment, never from a committed file

**Do Not:** commit any credential, and do not make scheduling a hard requirement — a manual
run must remain first-class.

---

---

## Milestone 2 — Period reports

Decomposed after ADR-0012, per the rule in `milestones.md` that the rendering decision
precedes decomposition: the answer changes what these tasks are. Because reports render
once to Markdown rather than per-platform, there is no per-adapter work here.

### TASK-016: Render a report to Markdown

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0012 (Decision), PRD US-007 |
| **ADR Reference** | ADR-0012 |
| **Milestone** | 2 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | — |
| **Status** | Done |

**Context:** The renderer turns the articles a window query returns into one Markdown
document. It is a pure function, which is what makes reproducibility testable rather than
aspirational.

**Implementation Instructions:**
1. Render a period header, a grouping, and per-article entries.
2. Include each article's source link — C12 applies to a report exactly as to a digest.
3. Handle the empty case as a statement, not an error.
4. Take every input as an argument; read no clock and no global state.

**Acceptance Criteria:**
- [ ] The same articles rendered twice produce byte-identical output, per `@AC-report-3`
- [ ] Every rendered article carries its source link
- [ ] An empty article list renders a statement that nothing was delivered, per `@AC-report-5`
- [ ] Ordering comes from the input list, never from dictionary iteration or the clock

**Do Not:** touch `DeliveryAdapter` — ADR-0012 rejected extending it, and the existing
adapter contract tests must pass untouched. Do not read the current time inside the renderer;
pass the window in, or the output stops being reproducible.

---

### TASK-017: Build a report from stored history

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0011 (delivered_between), ADR-0012, PRD US-007 |
| **ADR Reference** | ADR-0011, ADR-0012 |
| **Milestone** | 2 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | — |
| **Status** | Done |

**Context:** Reads a window out of the store and assembles what the renderer needs. The read
path `delivered_between` already exists, specified when the store was built so this milestone
would not reshape it.

**Implementation Instructions:**
1. Resolve the window from a caller-supplied period.
2. Query the store; construct no source and no delivery adapter.
3. Detect when the requested window reaches past the retention bound and report that fact.

**Acceptance Criteria:**
- [ ] A report covers exactly the articles delivered in the window, per `@AC-report-1`
- [ ] No source adapter is constructed and nothing is fetched, per `@AC-report-2`
- [ ] Stored history is byte-identical before and after building a report, per `@AC-report-4`
- [ ] A window extending past the retention bound is flagged so the report can say so, per `@AC-report-9`

**Do Not:** write to the store on a read path, and do not silently clamp a window that
exceeds retention — an unflagged clamp makes a 180-day report understate the period and read
as though the sector went quiet.

---

### TASK-018: Add the report command

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0012 (Decision), technical-spec §2.1 |
| **ADR Reference** | ADR-0012 |
| **Milestone** | 2 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-016, TASK-017 |
| **Status** | Done |

**Context:** The user-facing surface. ADR-0012 makes stdout the default sink, so the
capability is useful with no configuration and pipes into a file or a pager.

**Implementation Instructions:**
1. Add a command taking a period, defaulting to something sensible.
2. Print the rendered Markdown to stdout.
3. Exit non-zero only on a real failure; an empty period is a successful answer.

**Acceptance Criteria:**
- [ ] A period is selectable by the caller, per `@AC-report-8`
- [ ] Rendered Markdown goes to stdout and nothing is delivered, per `@AC-report-7`
- [ ] An empty period exits zero with an explanation, per `@AC-report-6`
- [ ] An unreadable store fails with a message naming it, rather than printing an empty report

**Do Not:** construct a delivery adapter in this path. Sending reports to a chat platform is
explicitly outside ADR-0012, and wiring it here would make M2 a delivery feature by accident.


---

## Milestone 3 — Reader context

Decomposed after ADR-0013 fixed the `profile` contract. Whether a profile makes relevance
*better* is not measured here — that is the brief's open question — so these tasks pin what
the software controls: that the reader's situation is validated, reaches the model, and is
explainable.

### TASK-020: Validate the reader profile

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0013 (Decision), technical-spec §2.2 |
| **ADR Reference** | ADR-0013 |
| **Milestone** | 3 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | Done |

**Context:** `profile` is a public contract users write into files they keep. A malformed
profile must fail in `dailyscout check`, before any paid LLM call.

**Acceptance Criteria:**
- [x] `profile` must be an object; its string fields strings, its list fields lists of non-empty strings, per `@AC-context-6`
- [x] An unknown field inside `profile` is an error naming it, so a misspelt `intrests` cannot be silently ignored
- [x] Every problem names its field in dotted form, such as `profile.watch`
- [x] A config with no `profile` validates exactly as before

**Do Not:** make unknown *top-level* keys errors — they stay warnings. The stricter rule
applies inside `profile` only, where a typo would silently change behaviour.

---

### TASK-021: Map `user_context` onto a profile

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0013 (Decision), technical-spec §2.4 |
| **ADR Reference** | ADR-0013 |
| **Milestone** | 3 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | TASK-020 |
| **Status** | Done |

**Context:** Existing configurations use `user_context`. They must keep working, and their
owners must learn the newer form exists.

**Acceptance Criteria:**
- [x] A `user_context`-only config is mapped onto an equivalent profile, per `@AC-context-5`
- [x] `focus` becomes `interests`, split on commas and trimmed
- [x] A deprecation warning names `profile` as the replacement
- [x] When both are present, `profile` wins and the warning says `user_context` was ignored

**Do Not:** remove `user_context` or make it an error in this milestone.

---

### TASK-022: Judge articles against the profile

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0013 (Decision), technical-spec §2.4 |
| **ADR Reference** | ADR-0013 |
| **Milestone** | 3 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-021 |
| **Status** | Done |

**Context:** The prompts are where a profile takes effect. The unconfigured default currently
judges every reader as a Polish/European tech-newsletter audience.

**Acceptance Criteria:**
- [x] Every non-empty profile field reaches the filtering prompt, per `@AC-context-1`
- [x] `ignore` and `watch` become explicit instructions, per `@AC-context-2` and `@AC-context-3`
- [x] The summarising prompt frames relevance for the stated `role`
- [x] With no profile, the prompt names no country, region or industry, per `@AC-context-4`
- [x] `config.example.json` carries a profile reproducing the previous default persona

**Do Not:** claim in docs or changelog that relevance has improved — nothing measures it yet.
Do not change the shape of the LLM tool schemas or the delivery payloads.

---

### TASK-023: Show why each article was selected in reports

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0013 (Decision), ADR-0012, PRD US-005 |
| **ADR Reference** | ADR-0012, ADR-0013 |
| **Milestone** | 3 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | Done |

**Context:** The filter's per-article reasoning has been produced and stored all along, and
never shown to anyone.

**Acceptance Criteria:**
- [x] Each article in a report shows its stored reason, per `@AC-context-7`
- [x] An article with no stored reason renders cleanly, with no empty label
- [x] Rendering stays deterministic, so `@AC-report-3` still holds

**Do Not:** add reasoning to chat digests — ADR-0013 keeps that a later, opt-in change, and
the delivery snapshots must not move.


## Milestone 4 — Breadth and depth

Decomposed deliverable by deliverable, each after its ADR: Hacker News after ADR-0014
(CHANGE-0005), combining sources after ADR-0015 (CHANGE-0006), article text after ADR-0017
(CHANGE-0007). Reddit is not built (ADR-0016).

### TASK-025: Validate the Hacker News settings

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0014 (Decision), technical-spec §2.2 |
| **ADR Reference** | ADR-0014 |
| **Milestone** | 4 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | Done |

**Context:** the two keys are a public contract. A threshold given as a string, or a story
count of zero, must fail in `dailyscout check` before any request is made.

**Acceptance Criteria:**
- [x] `hn_min_points` is an integer ≥ 0 and `hn_max_stories` an integer from 1 to 1000, per `@AC-hn-6`
- [x] A wrong type or out-of-range value is reported naming the key, alongside every other problem
- [x] Defaults are 100 and 30, and a config without either validates exactly as before

**Do Not:** reject the keys when another source is selected — they are inert there, as
`feed_path` is for Hacker News.

---

### TASK-026: Fetch stories from Hacker News

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0014 (Decision), technical-spec §2.3 |
| **ADR Reference** | ADR-0014 |
| **Milestone** | 4 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-025 |
| **Status** | Done |

**Context:** the adapter itself, registered as `hackernews`, so `"source": "hackernews"`
selects it with no change to `pipeline.py`.

**Acceptance Criteria:**
- [x] One request asks for stories within `hours_back` with at least `hn_min_points` points; results are ordered by points and capped at `hn_max_stories`, per `@AC-hn-1` and `@AC-hn-2`
- [x] A story links to its URL; a text post without one links its discussion page, per `@AC-hn-3`
- [x] The description states points and comments, then a text post's stripped text, capped at 500 characters, per `@AC-hn-4`
- [x] A network error, timeout, HTTP error or malformed response is logged at ERROR naming Hacker News and yields no articles, per `@AC-hn-5`
- [x] Socket operations time out after 10 seconds and the request is abandoned after 30 (NFR-001)
- [x] Every test runs without network access

**Do Not:** fetch comments or the linked page, or change the source contract — combining
sources is the next deliverable's decision.

---

### TASK-027: Document the Hacker News source

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0014 (Compliance) |
| **ADR Reference** | ADR-0014 |
| **Milestone** | 4 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-026 |
| **Status** | Done |

**Context:** the custom-source guide walks readers through writing a Hacker News adapter;
once one ships, the guide teaches duplicating a built-in.

**Acceptance Criteria:**
- [x] The configuration reference and `config.example.json` document both keys and the `hackernews` source
- [x] The custom-source guide uses an example that is not a built-in, and mentions `hackernews`
- [x] CHANGELOG records the new source under *Added*

**Do Not:** promise combined sources in the docs before they exist.

---

### TASK-029: Validate a list of sources

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0015 (Decision), technical-spec §2.2 |
| **ADR Reference** | ADR-0015 |
| **Milestone** | 4 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | Done |

**Context:** `source` becomes a string or a list. A malformed list must fail in `check`
before any request, and the string form must not change at all.

**Acceptance Criteria:**
- [x] `source` accepts a non-empty string, or a non-empty list of distinct non-empty strings, per `@AC-sources-6`
- [x] An empty list, a non-string or empty entry, and a repeated name are each reported naming the entry, such as `source[1]`
- [x] `check` resolves every listed name against the registry and reports each unknown one
- [x] A string `source` validates and resolves exactly as before, per `@AC-sources-5`

**Do Not:** combine anything yet — `run` with a list is TASK-030's.

---

### TASK-030: Combine the listed sources

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0015 (Decision), technical-spec §2.3, api-contracts §3.4 |
| **ADR Reference** | ADR-0015 |
| **Milestone** | 4 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-029 |
| **Status** | Done |

**Context:** `create_source` returns a `CombinedSource` for a list, so `pipeline.py` keeps
holding one `SourceAdapter`.

**Acceptance Criteria:**
- [x] Each listed source is fetched in order and the results are scored as one pool, per `@AC-sources-1`
- [x] A story with the same link or the same normalised title is kept once, as the first-listed source reported it, per `@AC-sources-2`
- [x] A source that raises is logged at ERROR naming it and the others still contribute, per `@AC-sources-3`
- [x] When no source contributes, the run ends without a digest and exits 1, per `@AC-sources-4`
- [x] A string `source` returns the single adapter, not a `CombinedSource`, per `@AC-sources-5`

**Do Not:** add per-source quotas or settings, or change `pipeline.py`.

---

### TASK-031: Document combined sources

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0015 (Compliance) |
| **ADR Reference** | ADR-0015 |
| **Milestone** | 4 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-030 |
| **Status** | Done |

**Context:** the reference and the source guide say one source serves a run.

**Acceptance Criteria:**
- [x] The configuration reference and `config.example.json` show the list form, its order rule and failure isolation
- [x] The custom-source guide says a third-party source can be listed with the built-ins
- [x] CHANGELOG records combined sources under *Added*

**Do Not:** document per-source quotas or settings objects; they do not exist.

---

### TASK-033: Validate the article-text settings and report the missing extra

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0017 (Decision), technical-spec §2.2 |
| **ADR Reference** | ADR-0017 |
| **Milestone** | 4 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | Done |

**Context:** two new keys and an optional dependency. A wrong value, or the feature enabled without its extra, must fail in `check` before anything is fetched.

**Acceptance Criteria:**
- [x] `fetch_article_text` is a boolean, default `false`; `article_text_max_chars` an integer from 500 to 20000, default 4000
- [x] With `fetch_article_text` true and the `fulltext` extra missing, `check` reports a problem naming the extra and `run` exits 1 before any source is fetched, per `@AC-fulltext-6`
- [x] With it false, nothing about the extra is checked, per `@AC-fulltext-3`
- [x] `pyproject.toml` declares the `fulltext` extra

**Do Not:** fetch anything; that is TASK-034.

---

### TASK-034: Fetch and extract an article's text

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0017 (Decision), technical-spec §2.4 |
| **ADR Reference** | ADR-0017 |
| **Milestone** | 4 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-033 |
| **Status** | Done |

**Context:** a fetcher that, given an article's link, returns its text or nothing, and never raises.

**Acceptance Criteria:**
- [x] `robots.txt` is read once per host per run and a disallowed page is not fetched, per `@AC-fulltext-5`
- [x] Only `text/html` up to 2 MB is parsed; text is extracted with trafilatura from the fetched HTML
- [x] An error, timeout, HTTP error, wrong type, oversize body or empty extraction yields nothing and is logged at INFO with the reason, per `@AC-fulltext-4`
- [x] Each page is bounded at 10 seconds per socket operation and 30 overall (NFR-001)
- [x] Every test runs without network access

**Do Not:** fetch more than one page per article, follow links, or store anything.

---

### TASK-035: Summarise from the article's text

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0017 (Decision), technical-spec §2.4, data-model `NewsArticle` |
| **ADR Reference** | ADR-0017 |
| **Milestone** | 4 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-034 |
| **Status** | Done |

**Context:** the step that uses the fetcher, and the prompt that uses its result.

**Acceptance Criteria:**
- [x] With `fetch_article_text` on, only the articles returned by filtering are fetched, after filtering and before summarising, per `@AC-fulltext-2`
- [x] The summarising prompt includes each fetched text, capped at `article_text_max_chars`, per `@AC-fulltext-1`
- [x] Off, or in a dry run, nothing is fetched and the prompts are byte-for-byte unchanged, per `@AC-fulltext-3`
- [x] An INFO line reports how many articles got their text

**Do Not:** change the scoring prompt, delivery payloads, or the summary fallback.

---

### TASK-036: Document article text

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0017 (Compliance) |
| **ADR Reference** | ADR-0017 |
| **Milestone** | 4 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-035 |
| **Status** | Done |

**Context:** the configuration reference and example, and the install instructions for the extra.

**Acceptance Criteria:**
- [x] The configuration reference documents both keys, the extra, what is fetched and when, and the politeness rules
- [x] `config.example.json` shows both keys
- [x] CHANGELOG records the feature under *Added*

**Do Not:** claim summaries are better — nothing measures that.

---

## Milestone 5 — Knowledge base

Decomposed after ADR-0023 (CHANGE-0008). Asking the knowledge base is a later milestone.

### TASK-038: Validate the knowledge-base settings

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0023 (Configuration), technical-spec §2.2 |
| **ADR Reference** | ADR-0023 |
| **Milestone** | 5 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | Done |

**Context:** three new keys; a wrong value must fail in `check`, before anything is built.

**Acceptance Criteria:**
- [x] `kb_path` is a non-empty string; when unset it resolves to a `knowledge-base` directory beside the store file
- [x] `kb_min_mentions` and `kb_max_articles_per_build` are integers of at least 1, defaulting to 3 and 300
- [x] `dailyscout check` reports an invalid value with the others, before any network call

**Do Not:** create any directory or table; that is TASK-039 and TASK-042.

---

### TASK-039: Store extractions and citations that outlive pruning

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0023 (What is stored), data-model, api-contracts §3.5 |
| **ADR Reference** | ADR-0023 |
| **Milestone** | 5 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | — |
| **Status** | Done |

**Context:** schema version 2 and the store methods the build reads and writes.

**Acceptance Criteria:**
- [x] Opening a version-1 store migrates it to version 2 by adding the four `kb_*` tables, leaving existing rows untouched
- [x] `ArticleStore` gains non-abstract methods for the knowledge base that raise `NotImplementedError` by default; `SQLiteArticleStore` implements them
- [x] Pruning by `retention_days` never deletes `kb_*` rows, so a cited article's title, link, source and date remain, per `@AC-kb-4`
- [x] Articles not yet extracted are returned oldest first, at most a given number, per `@AC-kb-7`

**Do Not:** call a model or render anything.

---

### TASK-040: Extract mentions from delivered articles

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0023 (What the model is asked), technical-spec §2.4 |
| **ADR Reference** | ADR-0023 |
| **Milestone** | 5 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-038 |
| **Status** | Done |

**Context:** the one model operation the knowledge base needs.

**Acceptance Criteria:**
- [x] `LLMAdapter.extract_mentions` exists, non-abstract, raising `NotImplementedError` by default; the four built-ins implement it with a forced tool call
- [x] Articles are framed as ADR-0019's escaped `<article>` elements over title, source, summary and reason
- [x] Answers are validated: an `article_number` of the call, once; names ≤80 and statements ≤300 characters; themes exactly one of the profile's interests; anything else ignored and logged, per `@AC-kb-8`
- [x] Usage is recorded as for scoring (ADR-0020)

**Do Not:** store or render anything; the command joins them.

---

### TASK-041: Render the knowledge base deterministically

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0023 (What is rendered), technical-spec knowledge-base section |
| **ADR Reference** | ADR-0023 |
| **Milestone** | 5 |
| **Priority** | P0 |
| **Effort** | L |
| **Blocked By** | TASK-039 |
| **Status** | Done |

**Context:** pages from stored extractions, with no model and no clock.

**Acceptance Criteria:**
- [x] Organisation pages for names cited by at least `kb_min_mentions` articles or matching `profile.watch` (case-insensitive), statements newest first, per `@AC-kb-1`
- [x] Every statement links its article with source and date, per `@AC-kb-2`; text is escaped and only `http(s)` links are live, per `@AC-kb-8`
- [x] Theme pages per matched interest and none without interests, per `@AC-kb-9`; month pages linking the pages that cite each article, per `@AC-kb-10`; an index
- [x] A change log derived from build ids, per `@AC-kb-6`
- [x] The same stored data renders the same bytes, per `@AC-kb-3`

**Do Not:** write to disk; the renderer returns files, the command writes them.

---

### TASK-042: Add `dailyscout kb build`

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0023 (The operation, Ownership), technical-spec §2.1 |
| **ADR Reference** | ADR-0023 |
| **Milestone** | 5 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-040, TASK-041 |
| **Status** | Done |

**Context:** the command that extracts, renders and writes.

**Acceptance Criteria:**
- [x] Only articles not yet extracted reach the model, at most `kb_max_articles_per_build`, with the remainder logged, per `@AC-kb-7`
- [x] A file in `kb_path` that is not in the manifest stops the build before anything is written, naming it, exit 1; `notes/` is never touched; files the manifest owns and no longer produces are deleted, per `@AC-kb-5`
- [x] With nothing delivered it says so, writes nothing and exits 0, per `@AC-kb-11`
- [x] A provider or store without knowledge-base support is reported in one line, exit 1
- [x] Usage and elapsed time are logged as for a run

**Do Not:** call the build from `dailyscout run`.

---

### TASK-043: Document the knowledge base

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0023 (Compliance) |
| **ADR Reference** | ADR-0023 |
| **Milestone** | 5 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-042 |
| **Status** | Done |

**Context:** the guide, the references and the CHANGELOG.

**Acceptance Criteria:**
- [x] A guide page explains what the knowledge base is, how to build and schedule it, the layout, `notes/`, cost and what it does not do
- [x] The configuration and CLI references document the keys and the command
- [x] README and the docs home list it; CHANGELOG records it under *Added*

**Do Not:** claim the pages are complete or insightful — nothing measures that.

---

## Milestone 6 — Asking the knowledge base

Decomposed after ADR-0024 (CHANGE-0009).

### TASK-045: Validate the asking setting

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0024 (Interfaces and configuration), technical-spec §2.2 |
| **ADR Reference** | ADR-0024 |
| **Milestone** | 6 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | To Do |

**Context:** one new key; a wrong value must fail in `check`.

**Acceptance Criteria:**
- [ ] `kb_ask_max_articles` is an integer of at least 1, defaulting to 20
- [ ] `dailyscout check` reports an invalid value with the others

**Do Not:** select or send anything; that is TASK-047 and TASK-048.

---

### TASK-046: Read stored summaries and reasons by link

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0024 (Interfaces and configuration), api-contracts §3.5 |
| **ADR Reference** | ADR-0024 |
| **Milestone** | 6 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | To Do |

**Context:** selection and answers use an article's summary and reason while its history is retained.

**Acceptance Criteria:**
- [ ] `ArticleStore.kb_article_texts(links)` exists, non-abstract, returning an empty dict by default
- [ ] `SQLiteArticleStore` returns the summary and reason of the latest delivery of each link still in history, and nothing for a pruned one, per `@AC-ask-6`
- [ ] The store's schema is unchanged

**Do Not:** write anything.

---

### TASK-047: Select the articles for a question

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0024 (Finding the articles), technical-spec knowledge-base section |
| **ADR Reference** | ADR-0024 |
| **Milestone** | 6 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-045, TASK-046 |
| **Status** | To Do |

**Context:** deterministic, offline selection of what one question sends.

**Acceptance Criteria:**
- [ ] One document per cited article: title, source, organisation names and statements, themes, and the stored summary and reason while retained
- [ ] BM25 (`k1` 1.2, `b` 0.75) over case-folded `\w+` tokens; an organisation named in the question as whole words, ignoring case, puts all its articles first, newest first, per `@AC-ask-1`
- [ ] Ties newest first, then by link; the same store and question always select the same articles, at most `kb_ask_max_articles`, per `@AC-ask-5`
- [ ] A question sharing no token with any document selects nothing, per `@AC-ask-3`

**Do Not:** call a model.

---

### TASK-048: Answer a question with cited sentences

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0024 (Answering), technical-spec §2.4, api-contracts §3.2 |
| **ADR Reference** | ADR-0024 |
| **Milestone** | 6 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | — |
| **Status** | To Do |

**Context:** the one model operation asking needs.

**Acceptance Criteria:**
- [ ] `LLMAdapter.answer_question` exists, non-abstract, raising `NotImplementedError` by default; `KBAnswer` is public; the four built-ins implement it with one forced tool call using `model_summarize`, else `model`
- [ ] Articles are framed as ADR-0019's escaped `<article>` elements and the question as an escaped `<question>` element, per `@AC-ask-7`
- [ ] Citations outside the call are dropped; a sentence left uncited is dropped and logged; at most 12 sentences of at most 400 characters, per `@AC-ask-2`
- [ ] `answerable` false, or no surviving sentence, gives an unanswered result, per `@AC-ask-4`; usage is recorded (ADR-0020), per `@AC-ask-5`

**Do Not:** select articles or print anything.

---

### TASK-049: Add `dailyscout kb ask`

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0024 (What is shown, The CLI command), technical-spec §2.1 |
| **ADR Reference** | ADR-0024 |
| **Milestone** | 6 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-047, TASK-048 |
| **Status** | To Do |

**Context:** the command that selects, answers and prints.

**Acceptance Criteria:**
- [ ] Prints each sentence with its citation numbers, then the cited articles' title, source, delivery date and link, per `@AC-ask-1` and `@AC-ask-6`
- [ ] Control characters other than newline are removed from everything printed, per `@AC-ask-7`
- [ ] Nothing selected: says the knowledge base holds nothing about it, no model call, exit 0, per `@AC-ask-3`; unanswered: says so, exit 0, per `@AC-ask-4`
- [ ] No knowledge base built: says to run `dailyscout kb build` first, exit 1, no call, per `@AC-ask-11`; a question over 500 characters, or a configuration, store or provider failure, exits 1

**Do Not:** start a server.

---

### TASK-050: Add the optional `mcp` extra

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0024 (The MCP server), pyproject.toml |
| **ADR Reference** | ADR-0024 |
| **Milestone** | 6 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | To Do |

**Context:** a dependency change, reviewed on its own.

**Acceptance Criteria:**
- [ ] `pip install "dailyscout[mcp]"` installs the official MCP Python SDK; the core dependencies are unchanged
- [ ] CI installs the extra, so the server's tests run
- [ ] Nothing outside `kb serve` imports it

**Do Not:** write the server.

---

### TASK-051: Add `dailyscout kb serve`, a read-only MCP server

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0024 (The MCP server), api-contracts |
| **ADR Reference** | ADR-0024 |
| **Milestone** | 6 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-049, TASK-050 |
| **Status** | To Do |

**Context:** the same reading and asking, offered to other agents over stdio.

**Acceptance Criteria:**
- [ ] `search`, `read_page` and `ask` return what selection, `kb build` and `kb ask` produce for the same request, per `@AC-ask-8`; `search` and `read_page` call no model
- [ ] Each call opens and closes the store; no tool writes; `read_page` renders in memory and refuses every path outside the rendered set, per `@AC-ask-9`
- [ ] Every tool description states that results contain third-party text, to be treated as data; logs go to stderr
- [ ] Without the extra, `kb serve` exits 1 naming the install command, before opening anything, per `@AC-ask-10`

**Do Not:** offer an HTTP transport or any tool that writes.

---

### TASK-052: Document asking

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0024 (Compliance) |
| **ADR Reference** | ADR-0024 |
| **Milestone** | 6 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-051 |
| **Status** | To Do |

**Context:** the guide, the references and the CHANGELOG.

**Acceptance Criteria:**
- [ ] The knowledge-base guide explains asking from the CLI and over MCP, with a client configuration example, cost, and what an answer does not promise
- [ ] The configuration and CLI references document the key and the commands
- [ ] CHANGELOG records it under *Added*

**Do Not:** claim answers are correct or complete — nothing measures that.

---

## Dependency Graph

```mermaid
graph TD
    T001["TASK-001<br/>Registry"] --> T002["TASK-002<br/>LLM"]
    T001 --> T003["TASK-003<br/>Delivery"]
    T001 --> T004["TASK-004<br/>Source"]
    T002 --> T005["TASK-005<br/>Drop dispatch"]
    T003 --> T005
    T004 --> T005
    T006["TASK-006<br/>Typed config"] --> T007["TASK-007<br/>Check command"]
    T008["TASK-008<br/>Scenarios"] --> T010["TASK-010<br/>Persist"]
    T009["TASK-009<br/>Storage ADR"] --> T010
    T010 --> T011["TASK-011<br/>Cross-run dedup"]
    T010 --> T012["TASK-012<br/>Prune"]
    T010 --> T013["TASK-013<br/>Scheduling"]
    T016["TASK-016<br/>Renderer"] --> T018["TASK-018<br/>report command"]
    T017["TASK-017<br/>Report builder"] --> T018
    T020["TASK-020<br/>Profile validation"] --> T021["TASK-021<br/>user_context mapping"]
    T021 --> T022["TASK-022<br/>Prompts use profile"]
    T023["TASK-023<br/>Reasoning in reports"]
    T025["TASK-025<br/>HN settings"] --> T026["TASK-026<br/>HN adapter"]
    T026 --> T027["TASK-027<br/>HN docs"]
    T029["TASK-029<br/>Source list validation"] --> T030["TASK-030<br/>CombinedSource"]
    T030 --> T031["TASK-031<br/>Combined docs"]
    T033["TASK-033<br/>Text settings + extra"] --> T034["TASK-034<br/>Fetcher"]
    T034 --> T035["TASK-035<br/>Summarise from text"]
    T035 --> T036["TASK-036<br/>Text docs"]
    T038["TASK-038<br/>KB settings"] --> T040["TASK-040<br/>Extract mentions"]
    T039["TASK-039<br/>Store v2"] --> T041["TASK-041<br/>Render"]
    T040 --> T042["TASK-042<br/>kb build"]
    T041 --> T042
    T042 --> T043["TASK-043<br/>KB docs"]
    T045["TASK-045<br/>Ask setting"] --> T047["TASK-047<br/>Select"]
    T046["TASK-046<br/>Stored texts"] --> T047
    T047 --> T049["TASK-049<br/>kb ask"]
    T048["TASK-048<br/>Answer call"] --> T049
    T049 --> T051["TASK-051<br/>kb serve"]
    T050["TASK-050<br/>mcp extra"] --> T051
    T051 --> T052["TASK-052<br/>Ask docs"]
```

TASK-006 and TASK-007 are independent of the registry chain and can run alongside it.
TASK-008 and TASK-009 have no blockers at all and can start immediately — both are
prerequisites the ADR-first and behaviour-first rules impose, not consequences of code.

## Backlog Status Summary

| Status | Count |
| --- | --- |
| To Do | 8 |
| In Progress | 0 |
| Done | 37 |
| Blocked | 0 |

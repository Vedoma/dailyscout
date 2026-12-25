# Implementation Backlog: Daily Scout

**Spec Version:** 1.117 | **Last Updated:** 2026-12-25
**Milestones:** [docs/plan/milestones.md](./milestones.md)

> **Decomposed to the horizon that is real.** M0–M4 are broken into tasks below, each M4
> deliverable decomposed after its ADR; all are done. M5, the knowledge base, is decomposed
> after ADR-0023 (CHANGE-0008), and M6, asking it, after ADR-0024 (CHANGE-0009). M7 is
> decomposed after ADR-0025 and ADR-0026 (CHANGE-0010, CHANGE-0011), and M8 after ADR-0027
> (CHANGE-0012), M9 after ADR-0028 (CHANGE-0013), M10 after ADR-0029 (CHANGE-0014), M11
> after ADR-0030 (CHANGE-0016), M12 after ADR-0031–ADR-0033 (CHANGE-0017), and M13 after
> ADR-0034–ADR-0036 (CHANGE-0018).
>
> Task IDs are sequential and never reused, including across `docs/changes/*/tasks.md`.
> The next free id is **TASK-128**. TASK-127 is defined in
> `docs/changes/CHANGE-0018-impact/tasks.md`. TASK-109 is defined in
> `docs/changes/archive/CHANGE-0017-research-assistant/tasks.md`. TASK-096 is defined in
> `docs/changes/archive/CHANGE-0016-research-papers/tasks.md`. TASK-089 and TASK-090 are defined in
> `docs/changes/archive/CHANGE-0015-digest-wording/tasks.md`. TASK-088 is defined in
> `docs/changes/archive/CHANGE-0014-price-suggestions/tasks.md`. TASK-084 is defined in
> `docs/changes/archive/CHANGE-0013-x-source/tasks.md`. TASK-078 is defined in
> `docs/changes/archive/CHANGE-0012-publication-sources/tasks.md`. TASK-062 and TASK-068 are defined in
> `docs/changes/archive/CHANGE-0010-scheduled-delivery/tasks.md` and
> `docs/changes/archive/CHANGE-0011-run-cost/tasks.md`. TASK-053 is defined in
> `docs/changes/archive/CHANGE-0009-kb-asking/tasks.md`. TASK-044 is defined in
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
| **Status** | Done |

**Context:** one new key; a wrong value must fail in `check`.

**Acceptance Criteria:**
- [x] `kb_ask_max_articles` is an integer of at least 1, defaulting to 20
- [x] `dailyscout check` reports an invalid value with the others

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
| **Status** | Done |

**Context:** selection and answers use an article's summary and reason while its history is retained.

**Acceptance Criteria:**
- [x] `ArticleStore.kb_article_texts(links)` exists, non-abstract, returning an empty dict by default
- [x] `SQLiteArticleStore` returns the summary and reason of the latest delivery of each link still in history, and nothing for a pruned one, per `@AC-ask-6`
- [x] The store's schema is unchanged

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
| **Status** | Done |

**Context:** deterministic, offline selection of what one question sends.

**Acceptance Criteria:**
- [x] One document per cited article: title, source, organisation names and statements, themes, and the stored summary and reason while retained
- [x] BM25 (`k1` 1.2, `b` 0.75) over case-folded `\w+` tokens; an organisation named in the question as whole words, ignoring case, puts all its articles first, newest first, per `@AC-ask-1`
- [x] Ties newest first, then by link; the same store and question always select the same articles, at most `kb_ask_max_articles`, per `@AC-ask-5`
- [x] A question sharing no token with any document selects nothing, per `@AC-ask-3`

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
| **Status** | Done |

**Context:** the one model operation asking needs.

**Acceptance Criteria:**
- [x] `LLMAdapter.answer_question` exists, non-abstract, raising `NotImplementedError` by default; `KBAnswer` is public; the four built-ins implement it with one forced tool call using `model_summarize`, else `model`
- [x] Articles are framed as ADR-0019's escaped `<article>` elements and the question as an escaped `<question>` element, per `@AC-ask-7`
- [x] Citations outside the call are dropped; a sentence left uncited is dropped and logged; at most 12 sentences of at most 400 characters, per `@AC-ask-2`
- [x] `answerable` false, or no surviving sentence, gives an unanswered result, per `@AC-ask-4`; usage is recorded (ADR-0020), per `@AC-ask-5`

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
| **Status** | Done |

**Context:** the command that selects, answers and prints.

**Acceptance Criteria:**
- [x] Prints each sentence with its citation numbers, then the cited articles' title, source, delivery date and link, per `@AC-ask-1` and `@AC-ask-6`
- [x] Control characters other than newline are removed from everything printed, per `@AC-ask-7`
- [x] Nothing selected: says the knowledge base holds nothing about it, no model call, exit 0, per `@AC-ask-3`; unanswered: says so, exit 0, per `@AC-ask-4`
- [x] No knowledge base built: says to run `dailyscout kb build` first, exit 1, no call, per `@AC-ask-11`; a question over 500 characters, or a configuration, store or provider failure, exits 1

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
| **Status** | Done |

**Context:** a dependency change, reviewed on its own.

**Acceptance Criteria:**
- [x] `pip install "dailyscout[mcp]"` installs the official MCP Python SDK; the core dependencies are unchanged
- [x] CI installs the extra, so the server's tests run
- [x] Nothing outside `kb serve` imports it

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
| **Status** | Done |

**Context:** the same reading and asking, offered to other agents over stdio.

**Acceptance Criteria:**
- [x] `search`, `read_page` and `ask` return what selection, `kb build` and `kb ask` produce for the same request, per `@AC-ask-8`; `search` and `read_page` call no model
- [x] Each call opens and closes the store; no tool writes; `read_page` renders in memory and refuses every path outside the rendered set, per `@AC-ask-9`
- [x] Every tool description states that results contain third-party text, to be treated as data; logs go to stderr
- [x] Without the extra, `kb serve` exits 1 naming the install command, before opening anything, per `@AC-ask-10`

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
| **Status** | Done |

**Context:** the guide, the references and the CHANGELOG.

**Acceptance Criteria:**
- [x] The knowledge-base guide explains asking from the CLI and over MCP, with a client configuration example, cost, and what an answer does not promise
- [x] The configuration and CLI references document the key and the commands
- [x] CHANGELOG records it under *Added*

**Do Not:** claim answers are correct or complete — nothing measures that.

---

## Milestone 7 — Collect continuously, deliver on a schedule, know the cost

Decomposed after ADR-0025 (CHANGE-0010) and ADR-0026 (CHANGE-0011).

### TASK-054: Validate the schedule settings

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0025 (Configuration), technical-spec §2.2 |
| **ADR Reference** | ADR-0025 |
| **Milestone** | 7 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | Done |

**Context:** four new keys; a wrong value must fail in `check`.

**Acceptance Criteria:**
- [x] `delivery_schedule` is `daily`, `weekly` or `monthly`, defaulting to `daily`; `delivery_weekday` is a weekday name, defaulting to `monday`; `delivery_day` is an integer from 1 to 28, defaulting to 1
- [x] `collect_max_per_run` is an integer of at least 1, defaulting to 30
- [x] `dailyscout check` reports every invalid value with the others

**Do Not:** change what a run does; that is TASK-058.

---

### TASK-055: Compute when a delivery is due

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0025 (Then, a delivery if one is due) |
| **ADR Reference** | ADR-0025 |
| **Milestone** | 7 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | TASK-054 |
| **Status** | Done |

**Context:** pure schedule arithmetic, tested apart from the pipeline.

**Acceptance Criteria:**
- [x] For a schedule and a time, the latest scheduled boundary at or before it and the next one after it, at 00:00 UTC
- [x] Due when there has never been a delivery or the last delivery is older than the latest boundary; a run a day late is due, and the next boundary follows the calendar, per `@AC-schedule-4`
- [x] Tested across a missed day, a month end, a year end and a leap day

**Do Not:** read the store or the clock; both are inputs.

---

### TASK-056: Keep collected articles in the store

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0025 (What is kept; Interfaces), api-contracts §3.5, data-model |
| **ADR Reference** | ADR-0025 |
| **Milestone** | 7 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | — |
| **Status** | Done |

**Context:** the store half of collection, as schema version 3.

**Acceptance Criteria:**
- [x] `ArticleStore` gains non-abstract `record_collection`, `has_collected`, `collected_since`, `collected_between`, `last_delivery_at`, `record_empty_delivery` and `supports_collection` (false by default)
- [x] `SQLiteArticleStore` implements them; a version-2 file is migrated in place, and an older one through every step
- [x] An empty delivery closes a period without articles; collected articles are pruned by `retention_days`
- [x] Delivered history and the knowledge-base tables are unchanged

**Do Not:** change the pipeline.

---

### TASK-057: Title a delivery with its period

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0025 (Interfaces), api-contracts §3.3 |
| **ADR Reference** | ADR-0025 |
| **Milestone** | 7 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | Done |

**Context:** a scheduled digest says which period it covers.

**Acceptance Criteria:**
- [x] `DeliveryAdapter.format_period_message(articles, title)` exists, non-abstract, returning `format_message(articles)` by default
- [x] Slack, Teams, Google Chat and email use the title in place of their daily heading; their daily output is unchanged
- [x] The title is escaped for each platform like any other text

**Do Not:** decide the title's wording; the pipeline passes it.

---

### TASK-058: Collect every run and deliver when due

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0025 (weekly and monthly), technical-spec §2.6 |
| **ADR Reference** | ADR-0025 |
| **Milestone** | 7 |
| **Priority** | P0 |
| **Effort** | L |
| **Blocked By** | TASK-055, TASK-056, TASK-057 |
| **Status** | Done |

**Context:** the pipeline change; daily stays as it is.

**Acceptance Criteria:**
- [x] Without a schedule or with `daily`, a run's behaviour and stored records are unchanged, per `@AC-schedule-1`
- [x] Otherwise a run drops links already delivered or collected, keeps at most `collect_max_per_run` scored articles, summarises and collects them, per `@AC-schedule-2` and `@AC-schedule-5`
- [x] When due, the `top_n_stories` highest-scored articles collected since the last delivery are delivered under a period title and recorded as delivered; the log says when the next delivery is when none is due, per `@AC-schedule-3`
- [x] A failed delivery records nothing; an empty period records an empty delivery and says so; left-out articles never reach a later digest, per `@AC-schedule-6` … `@AC-schedule-8`
- [x] A store without collection fails before fetching on a scheduled configuration, naming it, per `@AC-schedule-10`

**Do Not:** build the knowledge base from collected articles.

---

### TASK-059: Show the schedule in `check`

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0025 (Checking the configuration), technical-spec §2.1 |
| **ADR Reference** | ADR-0025 |
| **Milestone** | 7 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-055, TASK-056 |
| **Status** | Done |

**Context:** the reader can see when the next delivery is.

**Acceptance Criteria:**
- [x] For a weekly or monthly schedule, `check` prints the schedule and the date of the next delivery, per `@AC-schedule-9`
- [x] The date uses the store's last delivery when the store exists, and says the first run delivers when there has been none
- [x] `check` opens the store read-only and creates nothing

**Do Not:** fetch or deliver.

---

### TASK-060: Report everything collected

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0025 (A period report covers everything collected), technical-spec §2.6 |
| **ADR Reference** | ADR-0025 |
| **Milestone** | 7 |
| **Priority** | P1 |
| **Effort** | M |
| **Blocked By** | TASK-056 |
| **Status** | Done |

**Context:** a period report draws on everything collected, per the brief's outcome 2.

**Acceptance Criteria:**
- [x] `dailyscout report` lists every article delivered or collected in its window, once per link, per `@AC-schedule-6`
- [x] The header states how many were delivered and how many collected but not delivered
- [x] Rendering stays deterministic, per `@AC-report-3`, and a store without collection reports deliveries as before

**Do Not:** change the knowledge base.

---

### TASK-061: Document scheduled delivery

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0025 |
| **ADR Reference** | ADR-0025 |
| **Milestone** | 7 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-058, TASK-059, TASK-060 |
| **Status** | Done |

**Context:** readers and their agents need to know the keys and the rhythm.

**Acceptance Criteria:**
- [x] The configuration reference, CLI reference, scheduled-runs guide and agent setup guide describe the schedule, collection and its cost
- [x] CHANGELOG has an Added entry

**Do Not:** document cost; that is TASK-067.

---

### TASK-063: Validate `prices` and warn about unpriced models

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0026 (Prices come from configuration), technical-spec §2.2 |
| **ADR Reference** | ADR-0026 |
| **Milestone** | 7 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | Done |

**Context:** prices are the reader's; they must be well formed.

**Acceptance Criteria:**
- [x] `prices.currency` is three letters, defaulting to `USD`; `prices.models` maps model names to non-negative `input` and `output` per million tokens
- [x] `dailyscout check` reports invalid prices, and warns for each of `model`, `model_filter` and `model_summarize` that has no price
- [x] No price is bundled or fetched

**Do Not:** compute a cost.

---

### TASK-064: Log each command's cost

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0026 (Every run states its cost) |
| **ADR Reference** | ADR-0026 |
| **Milestone** | 7 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | TASK-063 |
| **Status** | Done |

**Context:** the money beside ADR-0020's usage lines.

**Acceptance Criteria:**
- [x] A pure function costs usage at given prices, per model and in total, and names unpriced models
- [x] `run`, `kb build` and `kb ask` log a cost line per priced model and a total, per `@AC-cost-1`
- [x] An unpriced model is reported with its tokens and named as unpriced, never costed at zero, per `@AC-cost-2`

**Do Not:** keep anything; that is TASK-065.

---

### TASK-065: Keep usage in a ledger

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0026 (Usage is kept in a ledger), api-contracts §3.5, data-model |
| **ADR Reference** | ADR-0026 |
| **Milestone** | 7 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-056 |
| **Status** | Done |

**Context:** a period's cost needs usage that outlives the log, as schema version 4.

**Acceptance Criteria:**
- [x] `ArticleStore.record_usage(command, usage)` and `usage_between(start, end)` exist, non-abstract; by default nothing is kept
- [x] `SQLiteArticleStore` keeps when, the command, the model, calls, input and output tokens and calls without counts; a version-3 file migrates in place; entries are pruned by `retention_days`
- [x] `run`, `kb build` and `kb ask` record their usage, per `@AC-cost-3`; `kb serve` records nothing, per `@AC-ask-9`
- [x] A failure to keep usage warns and never fails a delivered run, per `@AC-cost-6`

**Do Not:** store money; costs are computed when read, per `@AC-cost-5`.

---

### TASK-066: Add `dailyscout cost`

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0026 (dailyscout cost), technical-spec §2.1 |
| **ADR Reference** | ADR-0026 |
| **Milestone** | 7 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-064, TASK-065 |
| **Status** | Done |

**Context:** the reader sees a period's cost.

**Acceptance Criteria:**
- [x] `dailyscout cost [--since 30d]` prints the period, the total, per model (calls, tokens, cost or no price) and per command, per `@AC-cost-4`
- [x] It prints the average per day and a 30-day month at that average; an empty period exits 0
- [x] The period syntax and retention notice are `report`'s; costs use the prices configured now, per `@AC-cost-5`

**Do Not:** deliver anything.

---

### TASK-067: Document cost

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0026 |
| **ADR Reference** | ADR-0026 |
| **Milestone** | 7 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-066 |
| **Status** | Done |

**Context:** readers and their agents need to set prices.

**Acceptance Criteria:**
- [x] The configuration reference, CLI reference and agent setup guide describe `prices`, the cost lines and `dailyscout cost`, and tell the agent to look current prices up
- [x] CHANGELOG has an Added entry

**Do Not:** state any provider's price as fact.

---

## Milestone 8 — Substack, YouTube and blogs

Decomposed after ADR-0027 (CHANGE-0012).

### TASK-069: Keep each feed entry's content as article text

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0027 (Every feed's own text is read), technical-spec §2.3 |
| **ADR Reference** | ADR-0027 |
| **Milestone** | 8 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | — |
| **Status** | Done |

**Context:** Substack and many blogs carry the whole post in their feed; it is ignored today.

**Acceptance Criteria:**
- [x] The RSS source sets `text` from an entry's `content:encoded` or Atom `content`, converted to plain text and capped at `article_text_max_chars`; `description` stays the 500-character teaser, per `@AC-pub-1`
- [x] Summarising uses it as it uses fetched text (ADR-0017)
- [x] `fetch_article_text` fetches pages only for articles without text
- [x] An entry without content keeps `text` unset

**Do Not:** store the text; that is TASK-070.

---

### TASK-070: Keep article text in the store, for a year by default

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0027 (Text is kept), technical-spec §4.3, data-model |
| **ADR Reference** | ADR-0027 |
| **Milestone** | 8 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-069 |
| **Status** | Done |

**Context:** the brief asks for each item's full version, kept a year.

**Acceptance Criteria:**
- [x] Delivered and collected articles store their `text`, capped at `article_text_max_chars`; schema version 5 adds the column and migrates in place, per `@AC-pub-11`
- [x] Articles read back from the store carry their text
- [x] `retention_days` defaults to 365; a configuration that sets it keeps its value
- [x] ADR-0017's status history records that its storage clause is superseded

**Do Not:** show the text anywhere; that is TASK-071.

---

### TASK-071: Show stored text in a report

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0027 (Reading it back), technical-spec §2.7 |
| **ADR Reference** | ADR-0027 |
| **Milestone** | 8 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-070 |
| **Status** | Done |

**Context:** the reader reads an item's full version without opening the platform.

**Acceptance Criteria:**
- [x] `dailyscout report --with-text` shows each article's stored text below its summary, per `@AC-pub-10`
- [x] The text is rendered literally, as every other stored field (ADR-0019), keeping its paragraphs, and the original's link stays
- [x] Without the flag the report is unchanged

**Do Not:** add text to digests.

---

### TASK-072: Read paid Substack posts with the reader's login

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0027 (Substack), technical-spec §2.3, §5 |
| **ADR Reference** | ADR-0027 |
| **Milestone** | 8 |
| **Priority** | P1 |
| **Effort** | M |
| **Blocked By** | TASK-069 |
| **Status** | Done |

**Context:** a paid post's feed carries only a preview.

**Acceptance Criteria:**
- [x] Without `SUBSTACK_SID`, a Substack post is scored and summarised from its feed, per `@AC-pub-2`
- [x] With it, each article on an `https://*.substack.com` host that passed scoring is fetched by the article-text fetcher with the `substack.sid` cookie, honouring robots.txt, and its text replaces the preview, per `@AC-pub-3`
- [x] The cookie is sent to no other host, including after a redirect, and is never logged
- [x] A set `SUBSTACK_SID` without the `fulltext` extra fails before fetching; `check` lists the variable as optional

**Do Not:** log in, or read custom-domain posts with the cookie.

---

### TASK-073: Validate the YouTube settings

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0027 (YouTube), technical-spec §2.2 |
| **ADR Reference** | ADR-0027 |
| **Milestone** | 8 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | Done |

**Context:** three new keys; video analysis must be refused when it cannot run.

**Acceptance Criteria:**
- [x] `youtube_video_analysis` (boolean, default false), `youtube_video_model` (non-empty string, no default) and `youtube_max_videos_per_run` (integer ≥ 1, default 3) are validated
- [x] Analysis on without `youtube_video_model` is a problem `check` reports
- [x] With analysis on, `check` lists `GOOGLE_API_KEY`, and a missing `gemini` extra is a problem naming it

**Do Not:** call a model.

---

### TASK-074: Describe a video with the Gemini adapter

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0027 (YouTube), technical-spec §2.4, api-contracts §3.2 |
| **ADR Reference** | ADR-0027 |
| **Milestone** | 8 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | — |
| **Status** | Done |

**Context:** the one model operation video analysis needs.

**Acceptance Criteria:**
- [x] `LLMAdapter.describe_video(url, config) -> str | None` exists, non-abstract, raising `NotImplementedError` by default
- [x] The Gemini adapter gives the model the video's address as video input at low media resolution, with a prompt framing the video as untrusted data, and returns a plain-text account capped at `article_text_max_chars`
- [x] Its usage is recorded under `youtube_video_model` (ADR-0020)

**Do Not:** choose which videos are watched.

---

### TASK-075: Watch relevant videos

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0027 (YouTube), technical-spec §2.6 |
| **ADR Reference** | ADR-0027 |
| **Milestone** | 8 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-073, TASK-074 |
| **Status** | Done |

**Context:** the pipeline half of video analysis, in daily and scheduled runs alike.

**Acceptance Criteria:**
- [x] With analysis off, no video model is created or called, per `@AC-pub-4`
- [x] With it on, after scoring, the highest-scored YouTube articles up to `youtube_max_videos_per_run` are described and the account becomes their text, per `@AC-pub-5` and `@AC-pub-6`
- [x] A failed or empty description keeps the description, and the run continues, per `@AC-pub-7`
- [x] The video model's usage is logged, costed and kept like any other

**Do Not:** watch a video that did not pass scoring.

---

### TASK-076: Add `dailyscout discover`

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0027 (Blogs: dailyscout discover), technical-spec §2.1 |
| **ADR Reference** | ADR-0027 |
| **Milestone** | 8 |
| **Priority** | P1 |
| **Effort** | M |
| **Blocked By** | — |
| **Status** | Done |

**Context:** readers and agents find a page's feed without reading its HTML.

**Acceptance Criteria:**
- [x] `dailyscout discover URL` fetches the page once, bounded like a feed, and prints as JSON the feed entries its `<link rel="alternate">` RSS or Atom tags name, in page order, per `@AC-pub-8`
- [x] A YouTube `/channel/UC…` address maps to its feed without a fetch; a URL that is itself a feed is reported as one
- [x] A page with no feed says so and exits 1, suggesting a YouTube `/channel/` address on a consent page, per `@AC-pub-9`
- [x] It writes nothing

**Do Not:** add the entry to the feed file.

---

### TASK-077: Document Substack, YouTube and blogs

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0027 |
| **ADR Reference** | ADR-0027 |
| **Milestone** | 8 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-071, TASK-072, TASK-075, TASK-076 |
| **Status** | Done |

**Context:** readers and their agents need to add these sources.

**Acceptance Criteria:**
- [x] The configuration reference, CLI reference and agent setup guide describe adding Substack, YouTube and blog feeds, `discover`, the Substack login, video analysis and its cost, stored text and `--with-text`
- [x] CHANGELOG has Added entries, and the retention default change is called out

**Do Not:** name a Gemini model as a recommendation that will date.

---

## Milestone 9 — X

Decomposed after ADR-0028 (CHANGE-0013).

### TASK-079: Validate the X settings and source prices

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0028 (Configuration), technical-spec §2.2 |
| **ADR Reference** | ADR-0028 |
| **Milestone** | 9 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | Done |

**Context:** X's configuration and its price must be well formed before anything is read.

**Acceptance Criteria:**
- [x] `x` is an object: `accounts` (a list of `{username, id}`, both non-empty strings, the id digits), `include_replies` and `include_reposts` (booleans, default false), `max_posts_per_run` (integer ≥ 1, default 100) and `monthly_budget` (a number ≥ 0, optional); an unknown field is an error
- [x] `prices.sources` maps a source name to unit prices ≥ 0, such as `{"x": {"post_read": 0.005, "user_read": 0.01}}`
- [x] A `monthly_budget` without `prices.sources.x.post_read` fails `check`, per `@AC-x-6`
- [x] With `x` in `source`, `check` lists `X_BEARER_TOKEN`

**Do Not:** read anything from X.

---

### TASK-080: Count, price and cap what a source spends

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0028 (Spend: counted, priced, capped), api-contracts §3.1, §3.5, data-model |
| **ADR Reference** | ADR-0028 |
| **Milestone** | 9 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-079 |
| **Status** | Done |

**Context:** the spend machinery any paid source uses; X is the first.

**Acceptance Criteria:**
- [x] `SourceAdapter.usage()` (default empty) and `set_budget(remaining, prices)` (default nothing) exist, non-abstract; a combined source exposes its named parts
- [x] Before fetching, the pipeline passes each configured source its remaining month-to-date budget (calendar month, UTC) from the ledger and `prices.sources`; it names sources only as configuration keys
- [x] After fetching, each source's units are logged with their cost, per `@AC-x-3`, and kept in the ledger, whose schema version 6 adds a kind and a unit
- [x] `dailyscout cost` lists sources beside models

**Do Not:** read anything from X.

---

### TASK-081: Add the X source

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0028 (Fetching), technical-spec §2.3, §5 |
| **ADR Reference** | ADR-0028 |
| **Milestone** | 9 |
| **Priority** | P0 |
| **Effort** | L |
| **Blocked By** | TASK-079, TASK-080 |
| **Status** | Done |

**Context:** the adapter itself, against X's official API v2.

**Acceptance Criteria:**
- [x] `x` is a registered source; `from_env` fails naming `X_BEARER_TOKEN` when it is unset, before anything is fetched, per `@AC-x-7`
- [x] For each account, `GET /2/users/:id/tweets` with `start_time` at `hours_back`, excluding replies and reposts unless configured, paged up to 100, per `@AC-x-1` and `@AC-x-2`
- [x] Each post becomes an article with the first line as title, `https://x.com/<username>/status/<id>` as link, the full text (from `note_tweet` when present) as text, capped, and `X · @<username>` as source
- [x] No more posts are read than `max_posts_per_run` and the remaining budget allow, per `@AC-x-4` and `@AC-x-5`; reaching the budget is logged
- [x] A failed or refused request ends X's part with one line naming X, and the run goes on, per `@AC-x-9`; no handle is ever looked up during a run

**Do Not:** use any API but X's official v2, or scrape.

---

### TASK-082: Look up an X account with `discover`

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0028 (Configuration), technical-spec §2.1 |
| **ADR Reference** | ADR-0028 |
| **Milestone** | 9 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-081 |
| **Status** | Done |

**Context:** accounts are configured by id, so the one paid lookup happens when an account is added.

**Acceptance Criteria:**
- [x] `dailyscout discover https://x.com/<handle>` (or twitter.com) calls `GET /2/users/by/username/<handle>` with `X_BEARER_TOKEN` and prints the `{username, id}` entry for `x.accounts`, per `@AC-x-8`
- [x] It says that the lookup was one paid user read, and writes nothing
- [x] Without the token, or when the account does not exist, it says so and exits 1

**Do Not:** look up more than the one account given.

---

### TASK-083: Document X

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0028 |
| **ADR Reference** | ADR-0028 |
| **Milestone** | 9 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-081, TASK-082 |
| **Status** | Done |

**Context:** readers and their agents need to set X up and bound its cost.

**Acceptance Criteria:**
- [x] The sources guide, configuration reference, CLI reference and agent setup guide describe getting a token, adding accounts with `discover`, the bounds and the budget, and matching `hours_back` to the schedule
- [x] CHANGELOG has an Added entry

**Do Not:** state X's prices as fact; point to its pricing page.

---

## Milestone 10 — Suggested prices

Decomposed after ADR-0029 (CHANGE-0014).

### TASK-085: Read the community price list and match the configured models

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0029 (The command; The list is untrusted input), technical-spec §6, §8 |
| **ADR Reference** | ADR-0029 |
| **Milestone** | 10 |
| **Priority** | P1 |
| **Effort** | M |
| **Blocked By** | — |
| **Status** | Done |

**Context:** the list prices the same model once per host, so a suggestion is only as good as the match to the reader's own provider.

**Acceptance Criteria:**
- [x] The list is read from its published address with a timeout, parsed as JSON, and any failure to read or parse it is one error that says why, per `@AC-prices-4`
- [x] Each configured model (`configured_models`) matches only the entry the list assigns to the configured provider, under its own name or `<provider>/<model>`; with `litellm`, only the exact entry; anything else is reported as unknown, per `@AC-prices-2`
- [x] A suggestion is the entry's input and output per-token price times one million, used only when both are finite and non-negative; a long-context tier is flagged
- [x] A configured price that differs from the suggestion is reported beside it, per `@AC-prices-3`

**Do Not:** cache the list, read it outside this module, or follow its keys beyond the configured models.

---

### TASK-086: Add `dailyscout prices suggest`

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0029 (The command; What it never does), technical-spec §2.1, api-contracts §1 |
| **ADR Reference** | ADR-0029 |
| **Milestone** | 10 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-085 |
| **Status** | Done |

**Context:** the reader, or their agent, pastes the block; nothing is applied for them.

**Acceptance Criteria:**
- [x] `dailyscout prices suggest [--config PATH]` prints the list's address and the time it was read, a pasteable `prices` block, and a line for each unknown model, differing price and long-context tier, per `@AC-prices-1` … `@AC-prices-3`
- [x] A non-USD `currency` is noted as not converted, and the block says `USD`
- [x] It never writes the configuration; an unreadable list exits `1` with the reason and no block, per `@AC-prices-4`
- [x] A test pins that a run makes no request to the list's address, per `@AC-prices-5`

**Do Not:** add an option to write the configuration.

---

### TASK-087: Document suggested prices

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0029 |
| **ADR Reference** | ADR-0029 |
| **Milestone** | 10 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-086 |
| **Status** | Done |

**Context:** the agent setup guide still sends the reader's agent to each pricing page.

**Acceptance Criteria:**
- [x] The configuration reference's Cost section, the CLI reference, the agent setup guide and the README describe `prices suggest`, its source and that the reader checks and pastes
- [x] CHANGELOG has an Added entry

**Do Not:** state any price as fact in the documentation.

---

## Milestone 11 — Research papers

Decomposed after ADR-0030 (CHANGE-0016).

### TASK-091: Ship the catalog of disciplines

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0030 (The shipped catalog), technical-spec §2.3 |
| **ADR Reference** | ADR-0030 |
| **Milestone** | 11 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | Done |

**Context:** the discipline ids are a public surface; which catalogs serve them is Daily Scout's to maintain.

**Acceptance Criteria:**
- [x] `src/dailyscout/feeds/papers.json` holds ADR-0030's eighteen disciplines, each with a name and at least one catalog: a feed URL, or a Crossref `prefix` with an optional `institution` or `doi_stem`
- [x] A loader returns the disciplines in file order and refuses a malformed file; a test pins that every discipline has a name and a catalog
- [x] Every feed and query was read against the live catalog before merging, and any that failed is left out and named in the PR

**Do Not:** read the catalog from a reader's file, or add a discipline ADR-0030 does not list.

---

### TASK-092: Validate the `papers` settings

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0030 (Configuration), technical-spec §2.2, api-contracts §2 |
| **ADR Reference** | ADR-0030 |
| **Milestone** | 11 |
| **Priority** | P0 |
| **Effort** | S |
| **Blocked By** | TASK-091 |
| **Status** | Done |

**Context:** the reader names disciplines, not catalogs.

**Acceptance Criteria:**
- [x] `papers` is an object: `disciplines` (a list of ids), `max_per_run` (integer ≥ 1, default 200) and `contact_email` (a string, optional); an unknown field is an error
- [x] With `papers` in `source`, no disciplines fails `check`, saying one is needed, per `@AC-paper-3`
- [x] An unknown discipline fails `check`, naming it and listing the valid ids, per `@AC-paper-2`
- [x] `papers` needs no environment variable

**Do Not:** read any catalog.

---

### TASK-093: Add the `papers` source

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0030 (Reading), technical-spec §2.3, §5, api-contracts §3.4 |
| **ADR Reference** | ADR-0030 |
| **Milestone** | 11 |
| **Priority** | P0 |
| **Effort** | L |
| **Blocked By** | TASK-092 |
| **Status** | Done |

**Context:** one source over two kinds of catalog; every paper links to its own page.

**Acceptance Criteria:**
- [x] `papers` is registered lazily and reads each picked discipline's catalogs once, a catalog shared by two disciplines once, per `@AC-paper-1`
- [x] Feeds: arXiv's `replace` and `replace-cross` items are skipped and its preamble removed; Crossref: `posted-content` by prefix since the window, newest first, cursor-paged, narrowed by `institution` or `doi_stem`, versions above 1 skipped and versions of one DOI kept once, per `@AC-paper-6`
- [x] The window is `hours_back` from the listing time, per `@AC-paper-7`
- [x] Each paper is an article with ADR-0030's fields: the abstract as `description` and `text`, the catalog as `source`, the discipline as `region`, a link to the paper's page, per `@AC-paper-1`, `@AC-paper-5` and `@AC-paper-11`
- [x] A catalog that fails is logged by name and contributes nothing, per `@AC-paper-9`

**Do Not:** fetch a paper's page, or keep any state between runs.

---

### TASK-094: Bound the papers read and keep to each catalog's limits

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0030 (The bound; Limits and failures), technical-spec §2.3, §8 |
| **ADR Reference** | ADR-0030 |
| **Milestone** | 11 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-093 |
| **Status** | Done |

**Context:** everything a source returns is scored, and busy disciplines list hundreds of papers a day.

**Acceptance Criteria:**
- [x] At most `max_per_run` papers are returned, kept newest first by turns between catalogs, and the log gives each catalog's read and left-out counts, per `@AC-paper-8`
- [x] Requests to one host are sequential; arXiv's at least 3 seconds apart; Crossref's within its stated limit, else 1 a second, or 3 with `contact_email`; a 429 stops that catalog for the run, per `@AC-paper-10`
- [x] `contact_email` is sent as `mailto` in the `User-Agent` of requests to `api.crossref.org` only; a test pins that no other host receives it, per `@AC-paper-10`

**Do Not:** sleep in tests; inject the clock.

---

### TASK-095: Document research papers

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0030 |
| **ADR Reference** | ADR-0030 |
| **Milestone** | 11 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-094 |
| **Status** | Done |

**Context:** the reader needs the ids, the bound's cost and how to add catalogs Daily Scout does not ship.

**Acceptance Criteria:**
- [x] The sources guide, the configuration reference and the README describe `papers`, its disciplines and catalogs, the bound and its cost, and adding PubMed, NBER or NEP as the reader's own feeds
- [x] CHANGELOG has an Added entry

**Do Not:** promise a catalog's contents, which can change in any release.

---

## Milestone 12 — Research assistant

Decomposed after ADR-0031, ADR-0032 and ADR-0033 (CHANGE-0017).

### TASK-097: Store kept articles, topics and places (schema 7)

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0031 (What is stored), technical-spec §4.3, api-contracts §3.5 |
| **ADR Reference** | ADR-0031 |
| **Milestone** | 12 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | — |
| **Status** | Done |

**Context:** everything else in M12 reads what this stores.

**Acceptance Criteria:**
- [x] A schema-6 store opens as schema 7 in place: `kb_mentions` accepts `topic` and `place` with every row kept, `kb_citations` gains `region` and `delivered`, `collected_articles` gains `kept_only`, per `@AC-kbinfo-8`
- [x] `record_kept` stores articles with `kept_only` set, skipping links already kept or delivered; `collected_since` and the report paths never return them, per `@AC-kbinfo-3`
- [x] Kept articles are pruned by age, and the citations of extracted ones stay, per `@AC-kbinfo-9`
- [x] `ArticleStore.record_kept` raises `NotImplementedError` by default

**Do Not:** change what a run records when `kb_scope` is `delivered`.

---

### TASK-098: `kb_scope` — daily runs keep, builds extract kept articles

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0031 (Which articles reach the knowledge base), technical-spec §2.2, §2.6, §2.8, api-contracts §2 |
| **ADR Reference** | ADR-0031 |
| **Milestone** | 12 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-097 |
| **Status** | Done |

**Context:** the knowledge base learns from what a run judged relevant, not only from the digest.

**Acceptance Criteria:**
- [x] `kb_scope` accepts `delivered` (default) and `kept`; anything else fails `check`; `kept` with a store that cannot keep fails the run's start-up check
- [x] With `kept`, a daily run delivers the same digest as with `delivered` and then keeps up to `collect_max_per_run` further relevant articles, unsummarised, per `@AC-kbinfo-1`
- [x] With `kept`, `kb build` extracts delivered, collected and kept articles once per link, oldest first, within `kb_max_articles_per_build`; an unsummarised article is presented with its snippet; with `delivered`, only delivered articles, per `@AC-kbinfo-2`
- [x] A kept article delivered later is marked delivered at the next build

**Do Not:** summarise a kept article.

---

### TASK-099: Extract topics and places; map places to areas

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0031 (Topics and places; Areas, by code), technical-spec §2.4, §2.8 |
| **ADR Reference** | ADR-0031 |
| **Milestone** | 12 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-097 |
| **Status** | Done |

**Context:** trends need topics and regions need places.

**Acceptance Criteria:**
- [x] The extraction tool asks for at most 5 topics and 5 places per article, each with a statement; the four built-in adapters send it, per `@AC-kbinfo-4`
- [x] A topic or place outside its bounds is ignored and logged, and the rest of the answer counts, per `@AC-kbinfo-6`
- [x] `kb/areas.py` maps place names and aliases to the seven areas ignoring case; an unknown place belongs to no area, per `@AC-kbinfo-5`; a test pins that every value is one of the seven

**Do Not:** let the model name an area.

---

### TASK-100: Topic and area pages

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0031 (What is rendered), technical-spec §2.8 |
| **ADR Reference** | ADR-0031 |
| **Milestone** | 12 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-099 |
| **Status** | Done |

**Context:** the knowledge base stays readable without asking it anything.

**Acceptance Criteria:**
- [x] `topics/<slug>.md` for each topic named by at least `kb_min_mentions` articles, and `areas/<slug>.md` for each area with an article, newest first with statements; the index links both, per `@AC-kbinfo-7`
- [x] Rendering stays deterministic and escapes stored text as ADR-0019 requires; `read_page` serves the new pages

**Do Not:** call a model while rendering.

---

### TASK-101: `kb trends` and the MCP `trends` tool

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0032 (6. Trends; 7. The MCP server), technical-spec §2.8, api-contracts §1 |
| **ADR Reference** | ADR-0032 |
| **Milestone** | 12 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-099 |
| **Status** | Done |

**Context:** "what is rising" is a count, not a guess.

**Acceptance Criteria:**
- [x] `dailyscout kb trends` ranks topics and organisations by the rise between the last window and the one before, shows both counts as numbers and the three most recent articles, and calls no model, per `@AC-research-7`
- [x] `--about` and `--area` narrow what is counted, per `@AC-research-8`; `--since` and `--limit` are validated
- [x] The MCP `trends` tool returns the same result as data, read-only, per `@AC-research-9`

**Do Not:** count an article twice for the same topic.

---

### TASK-102: Plan the question

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0032 (1. Planning the question), technical-spec §2.4, api-contracts §2, §3.2 |
| **ADR Reference** | ADR-0032 |
| **Milestone** | 12 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-099 |
| **Status** | Done |

**Context:** the reader's words are not always the articles' words.

**Acceptance Criteria:**
- [x] `LLMAdapter.plan_question` raises `NotImplementedError` by default; the four built-in adapters implement it with the `plan_search` tool, its usage recorded
- [x] Each field of the plan is validated within ADR-0032's bounds; a failure or an unusable answer is logged and asking goes on with the question's words, per `@AC-research-2`
- [x] `kb_ask_plan` (default `true`) is validated; with `false`, no planning call is made, per `@AC-research-10`

**Do Not:** let the plan add an article that the store does not hold.

---

### TASK-103: Planned selection and figures

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0032 (2. Selecting; 3. Figures), technical-spec §2.8 |
| **ADR Reference** | ADR-0032 |
| **Milestone** | 12 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-102 |
| **Status** | Done |

**Context:** the right articles, from the right period and regions, and an honest count of them.

**Acceptance Criteria:**
- [x] Selection weighs the plan's terms below the question's, puts recent articles first with `since_days`, and shares slots between the areas the plan names, per `@AC-research-1`, `-3`, `-4`; it stays deterministic and `search` agrees with `ask`
- [x] The figures (count, period, per area, areas with none, top topics) are computed from the selection alone, per `@AC-research-5`
- [x] `kb_ask_max_articles` defaults to 30

**Do Not:** let the model's answer change a figure.

---

### TASK-104: Sections and suggestions

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0032 (4. The answer; 5. What is shown; 7. The MCP server), technical-spec §2.8, api-contracts §1, §3.2 |
| **ADR Reference** | ADR-0032 |
| **Milestone** | 12 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-103 |
| **Status** | Done |

**Context:** an organised answer, and advice that says what it rests on.

**Acceptance Criteria:**
- [x] The answer tool returns sections and suggestions within ADR-0032's bounds; any sentence or suggestion citing nothing from the call is dropped and logged, per `@AC-research-6`; `KBAnswer.sentences` still lists every sentence
- [x] `kb ask` prints sections, labelled suggestions, the figures line and sources with their area, "read" for a kept article; `--format markdown` prints the same, escaped
- [x] The MCP `ask` returns sections, suggestions and figures, per `@AC-research-9`

**Do Not:** show a suggestion as anything but Daily Scout's inference.

---

### TASK-105: Feed collections

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0033 (The setting), technical-spec §2.3, api-contracts §2 |
| **ADR Reference** | ADR-0033 |
| **Milestone** | 12 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | Done |

**Context:** a reader picks checked feeds for their field by name.

**Acceptance Criteria:**
- [x] `feed_collections` reads the named collections from package data, merged by region in order, each URL once, with `feed_path` when both are set, per `@AC-feeds-1`, `-3`; with neither, as before, per `@AC-feeds-2`
- [x] `check` rejects an unknown name, a repeated name and an empty list, naming the collections that exist, per `@AC-feeds-4`
- [x] `default` is a collection holding today's bundled feeds

**Do Not:** change what a reader with no `feed_collections` reads.

---

### TASK-106: Ship the health-AI, health-regulation and veterinary collections

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0033 (The collections shipped) |
| **ADR Reference** | ADR-0033 |
| **Milestone** | 12 |
| **Priority** | P1 |
| **Effort** | M |
| **Blocked By** | TASK-105 |
| **Status** | Done |

**Context:** the owner's examples are veterinary medicine and AI in healthcare under European regulation.

**Acceptance Criteria:**
- [x] `health-ai`, `health-regulation` and `veterinary` ship, every feed fetched with feedparser's own User-Agent and found alive, with links, before merging; a feed that refused is left out and named in the PR
- [x] A test pins that every shipped collection is well formed, per `@AC-feeds-5`

**Do Not:** work around a feed that refuses automated readers.

---

### TASK-107: Document the research assistant

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0031, ADR-0032, ADR-0033; the guides and references |
| **ADR Reference** | ADR-0031, ADR-0032, ADR-0033 |
| **Milestone** | 12 |
| **Priority** | P1 |
| **Effort** | M |
| **Blocked By** | TASK-098, TASK-100, TASK-101, TASK-104, TASK-106 |
| **Status** | Done |

**Context:** a reader should get from install to the owner's example questions by following one guide.

**Acceptance Criteria:**
- [x] A research-assistant guide: a configuration for a field, building, asking, trends, the MCP server, what it costs and how to bound it, and what suggestions are and are not
- [x] The configuration and CLI references, the knowledge-base guides, the feed-collections list with the date each was checked, the README and the CHANGELOG are updated

**Do Not:** describe a suggestion as advice.

---

### TASK-108: Date a feed item by its update time when it has no publication time

| Field | Value |
|-------|-------|
| **Spec Reference** | technical-spec §2.3 (the RSS source's window) |
| **ADR Reference** | — (a fix; no new contract) |
| **Milestone** | 12 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | Done |

**Context:** GOV.UK and canada.ca Atom feeds date items only with `<updated>`, and RSS 1.0 feeds only with `dc:date`; feedparser gives them no publication time, so the RSS source treats them as undated, ignores `hours_back` and sends them for scoring on every run. Found while checking the TASK-106 collections (2026-12-17).

**Acceptance Criteria:**
- [x] An item with no publication time is dated by its update time, and the `hours_back` window applies to it; an item with neither stays undated, as before
- [x] A test with an Atom item dated only by `<updated>` and an RSS 1.0 item dated only by `dc:date`; the spec and CHANGELOG say so

**Do Not:** prefer the update time over a publication time the item carries.

---

## Milestone 13 — Impact on what the reader has at stake

Decomposed after ADR-0034, ADR-0035 and ADR-0036 (CHANGE-0018).

### TASK-110: Store impacts, coverage and scored links (schema 8)

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0034 (What is stored), ADR-0035 (An article is not scored twice), ADR-0036 (What a run records); technical-spec §4.3, api-contracts §3.5 |
| **ADR Reference** | ADR-0034, ADR-0035, ADR-0036 |
| **Milestone** | 13 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | — |
| **Status** | To Do |

**Context:** One released schema version carries every table M13 needs, so a reader migrates once.

**Acceptance Criteria:**
- [ ] Schema 8 adds `impacts`, `impact_articles`, `impact_checks`, the scored links and the coverage records; a schema 7 store migrates in place and keeps its rows
- [ ] `ArticleStore` gains the matching methods, non-abstract, and a store without them can say so; the SQLite store implements them
- [ ] Impacts, checks and coverage are pruned after `retention_days`; scored links after 30 days or `retention_days`, whichever is less

**Do Not:** write to any of these tables when no stakes are set, except the scored links on `once-daily`.

---

### TASK-111: The `stakes` setting

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0034 (Declaring stakes); `@AC-impact-7`, `@AC-impact-8`; technical-spec §2.2, api-contracts §2 |
| **ADR Reference** | ADR-0034 |
| **Milestone** | 13 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | — |
| **Status** | To Do |

**Context:** The reader declares what they have at stake, in the configuration or in a file of its own.

**Acceptance Criteria:**
- [ ] `stakes` takes a list or the path of a JSON file, and `impact_max_per_run` defaults to 20; every bound in ADR-0034 is checked by `dailyscout check` and before a run fetches, naming the stake and the field, per `@AC-impact-7`
- [ ] A stake past its `until` date is not sent to a model and each run logs that it has ended, per `@AC-impact-8`

**Do Not:** log a stake's `about`, `depends_on` or `changes_if`.

---

### TASK-112: Mark the articles that may concern a stake while scoring

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0034 (Marking, in the scoring call); `@AC-impact-2`, `@AC-impact-9`; technical-spec §2.4, api-contracts §3.2 |
| **ADR Reference** | ADR-0034 |
| **Milestone** | 13 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-111 |
| **Status** | To Do |

**Context:** Scoring already reads every new article, so marking there costs no extra call.

**Acceptance Criteria:**
- [ ] With stakes, the four adapters' scoring prompt lists them and the answer's marks are kept in `NewsArticle.stakes` whatever the score, per `@AC-impact-2`; numbers that were not listed are dropped and logged
- [ ] Without stakes, the scoring prompt and tool schema are byte for byte what they were, per `@AC-impact-9`

**Do Not:** let a stake change an article's score.

---

### TASK-113: Judge marked articles and check the evidence

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0034 (Judging the marked articles; Checking the evidence); `@AC-impact-3`, `@AC-impact-4`, `@AC-impact-5`, `@AC-impact-10`; technical-spec §2.4, api-contracts §3.2 |
| **ADR Reference** | ADR-0034 |
| **Milestone** | 13 |
| **Priority** | P0 |
| **Effort** | L |
| **Blocked By** | TASK-111 |
| **Status** | To Do |

**Context:** The model proposes an impact; code decides whether its evidence stands.

**Acceptance Criteria:**
- [ ] `LLMAdapter.assess_impact` is non-abstract and implemented by the four built-in adapters with a forced tool call; several articles on one event are one impact, per `@AC-impact-5`
- [ ] A quote that is not in the text the model was given lowers the impact one level and is never shown, per `@AC-impact-4`; no impact is confirmed without its quote
- [ ] An invented stake, article or level drops that impact alone, and text in an article cannot add one, per `@AC-impact-10`

**Do Not:** correct or complete a quote that does not match.

---

### TASK-114: Judge, record and retry impacts in a run

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0034 (Judging the marked articles; What is stored); `@AC-impact-1`, `@AC-impact-2`, `@AC-impact-6`, `@AC-impact-9`, `@AC-impact-11`; technical-spec §2.6 |
| **ADR Reference** | ADR-0034 |
| **Milestone** | 13 |
| **Priority** | P0 |
| **Effort** | L |
| **Blocked By** | TASK-110, TASK-112, TASK-113 |
| **Status** | To Do |

**Context:** The pipeline ties marking, judging and the store together.

**Acceptance Criteria:**
- [ ] Marked articles are judged highest score first up to `impact_max_per_run`, below-threshold ones included, and each outcome is stored with its reason; an event already recorded is not recorded as new, per `@AC-impact-6`
- [ ] An article whose judging failed is judged by the next run, per `@AC-impact-11`
- [ ] An adapter or a store without support fails at start-up, by name; without stakes the run makes the same calls and writes the same rows as before, per `@AC-impact-9`

**Do Not:** abort a run because judging failed.

---

### TASK-115: Briefings in the four delivery adapters

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0035 (How messages reach a destination); `@AC-alert-1`, `@AC-impact-3`, `@AC-impact-10`; technical-spec §2.5, api-contracts §3.3 |
| **ADR Reference** | ADR-0035 |
| **Milestone** | 13 |
| **Priority** | P0 |
| **Effort** | L |
| **Blocked By** | — |
| **Status** | To Do |

**Context:** One value type says what a message holds, and each platform renders it.

**Acceptance Criteria:**
- [ ] `Briefing`, `DeliveryAdapter.format_briefing` and `supports_briefing()` exist, non-abstract; Slack, Teams, Google Chat and email render an alert, a digest with impacts and a quiet note
- [ ] Snapshot tests on each platform escape hostile text in every field and name the level in words, per `@AC-impact-3` and `@AC-impact-10`
- [ ] A third-party adapter is called exactly as before when no stakes are set, pinned by a test

**Do Not:** signal a level by colour or symbol alone (C6).

---

### TASK-116: Open the digest with impacts

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0034 (What is shown), ADR-0035 (Told once, never lost); `@AC-impact-1`, `@AC-impact-3`; technical-spec §2.5, §2.6 |
| **ADR Reference** | ADR-0034, ADR-0035 |
| **Milestone** | 13 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | TASK-114, TASK-115 |
| **Status** | To Do |

**Context:** An impact the reader has not been told about opens the next digest, on every schedule.

**Acceptance Criteria:**
- [ ] Untold impacts open the digest grouped by stake, direct before possible, each with its effect, quote and links, per `@AC-impact-1`; an unconfirmed one is called unconfirmed
- [ ] Their articles are not repeated below and do not count towards `top_n_stories`; an impact is recorded as told only after the message is accepted

**Do Not:** drop an impact because the digest has no other article.

---

### TASK-117: Alerts

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0035 (What interrupts; The limit; Told once, never lost; Preview); `@AC-alert-1` … `@AC-alert-7`, `@AC-alert-10`, `@AC-alert-11`; technical-spec §2.2, §2.6, api-contracts §1, §2 |
| **ADR Reference** | ADR-0035 |
| **Milestone** | 13 |
| **Priority** | P0 |
| **Effort** | L |
| **Blocked By** | TASK-116 |
| **Status** | To Do |

**Context:** Only a confirmed direct impact interrupts, and only so many times a day.

**Acceptance Criteria:**
- [ ] One message carries a run's alerts, and only direct, confirmed, untold impacts that repeat nothing can be in it, per `@AC-alert-1` and `@AC-alert-2`
- [ ] `alerts.max_per_day` holds over any 24 hours and 0 sends none, per `@AC-alert-3` and `@AC-alert-6`; what is held back opens the next digest
- [ ] An impact is told once, a refused alert is sent again, `alerts.delivery_platform` is honoured, and an alert and a digest due at the same place are one message, per `@AC-alert-4`, `@AC-alert-5`, `@AC-alert-7` and `@AC-alert-11`
- [ ] `run --dry-run` prints what would be an alert and what would wait, and sends and records nothing, per `@AC-alert-10`

**Do Not:** record an alert before the destination has accepted it.

---

### TASK-118: The `once-daily` schedule

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0035 (One digest a day from frequent runs); `@AC-alert-8`; technical-spec §2.2, §2.6, api-contracts §2 |
| **ADR Reference** | ADR-0035 |
| **Milestone** | 13 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | — |
| **Status** | To Do |

**Context:** Hourly runs should mean prompt alerts and one digest, not hourly digests.

**Acceptance Criteria:**
- [ ] `delivery_schedule: "once-daily"` collects on every run and delivers at the first run at or after `delivery_hour` (0 to 23, UTC, default 0); 24 hourly runs deliver one digest, per `@AC-alert-8`
- [ ] A missed run delays the digest and loses nothing; `daily` keeps its meaning and stays the default

**Do Not:** change what an existing `daily`, `weekly` or `monthly` configuration does.

---

### TASK-119: Do not score the same article twice

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0035 (An article is not scored twice); `@AC-alert-9`; technical-spec §2.6, §4.3 |
| **ADR Reference** | ADR-0035 |
| **Milestone** | 13 |
| **Priority** | P1 |
| **Effort** | M |
| **Blocked By** | TASK-110, TASK-112, TASK-118 |
| **Status** | To Do |

**Context:** An irrelevant article stays within `hours_back` for a day, and every hourly run would pay to score it.

**Acceptance Criteria:**
- [ ] With stakes or on `once-daily`, links scored as irrelevant and marked for no stake are remembered with a fingerprint of the profile, stakes, model and `min_relevance_score`, and are not scored again while it is the same, per `@AC-alert-9`
- [ ] A changed profile or stake scores them afresh; an article whose scoring failed is not remembered

**Do Not:** store the profile or the stakes themselves in the fingerprint.

---

### TASK-120: Sources report what answered

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0036 (What a source reports); `@AC-coverage-2`; technical-spec §2.3, api-contracts §3.4 |
| **ADR Reference** | ADR-0036 |
| **Milestone** | 13 |
| **Priority** | P0 |
| **Effort** | M |
| **Blocked By** | — |
| **Status** | To Do |

**Context:** A failed feed is one log line today, and a page that is not a feed is not even that.

**Acceptance Criteria:**
- [ ] `SourceAdapter.checks()` is non-abstract; `rss` reports each feed, `papers` each catalog, `x` each account, `hackernews` one, and a combined source joins its parts
- [ ] A feed that raises or holds no entry did not answer, one with entries but none new did, and an adapter without `checks()` counts as one source, per `@AC-coverage-2`

**Do Not:** change which articles a source returns.

---

### TASK-121: The coverage statement, the quiet note and exit codes

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0036 (What a run records; The coverage statement; The quiet note; Exit codes); `@AC-coverage-1` … `@AC-coverage-6`; technical-spec §2.2, §2.6, api-contracts §1, §2 |
| **ADR Reference** | ADR-0036 |
| **Milestone** | 13 |
| **Priority** | P0 |
| **Effort** | L |
| **Blocked By** | TASK-116, TASK-118, TASK-120 |
| **Status** | To Do |

**Context:** Silence must mean that Daily Scout looked, and say what it looked at.

**Acceptance Criteria:**
- [ ] Each run with stakes stores its coverage, and every digest ends with a statement counted by code over the runs since the last one, naming sources that never answered and what was left out, per `@AC-coverage-2`, `@AC-coverage-4` and `@AC-coverage-5`
- [ ] A due and empty digest sends a quiet note unless `quiet_note` is false, per `@AC-coverage-1`; when no source answered or nothing could be scored, the note says it could not check and the run exits 1, per `@AC-coverage-3`
- [ ] A run that looked and found nothing exits 0 with stakes, per `@AC-coverage-6`, and exit codes without stakes are unchanged

**Do Not:** say "quiet" when nothing could be read or scored.

---

### TASK-122: `dailyscout impact`

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0036 (Impact on request); `@AC-coverage-4`, `@AC-coverage-7`; technical-spec §2.1, api-contracts §1 |
| **ADR Reference** | ADR-0036 |
| **Milestone** | 13 |
| **Priority** | P1 |
| **Effort** | M |
| **Blocked By** | TASK-114, TASK-121 |
| **Status** | To Do |

**Context:** What has affected this project is a question the store can answer for free.

**Acceptance Criteria:**
- [ ] `dailyscout impact` lists recorded impacts by stake with date, level, effect, quote and links, and ends with the coverage statement, per `@AC-coverage-7`; `--stake`, `--since` and `--format` work, and an ended or removed stake can still be named
- [ ] `--near-misses` lists the articles set aside, each with its reason, per `@AC-coverage-4`
- [ ] It calls no model and writes nothing; an unknown stake exits 1 and names the known ones

**Do Not:** need a model key to run.

---

### TASK-123: Stakes in the knowledge base

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0036 (In the knowledge base and for agents); `@AC-coverage-8`, `@AC-coverage-9`; technical-spec §2.8 |
| **ADR Reference** | ADR-0036 |
| **Milestone** | 13 |
| **Priority** | P1 |
| **Effort** | M |
| **Blocked By** | TASK-114 |
| **Status** | To Do |

**Context:** The knowledge base should know what the reader has at stake.

**Acceptance Criteria:**
- [ ] `kb build` writes `stakes/<slug>.md` for each stake with a recorded impact and lists the pages in the index, calling no model for them, per `@AC-coverage-8`
- [ ] `kb ask` gives the planning call a named stake's `about` and `depends_on`, and code adds `depends_on` to the search terms with or without a plan, per `@AC-coverage-9`

**Do Not:** send a stake the question does not name.

---

### TASK-124: The MCP `impact` tool

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0036 (In the knowledge base and for agents); `@AC-coverage-10`; technical-spec §2.8, api-contracts §1 |
| **ADR Reference** | ADR-0036 |
| **Milestone** | 13 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-122 |
| **Status** | To Do |

**Context:** A connected agent can ask what has affected a stake.

**Acceptance Criteria:**
- [ ] A read-only `impact` tool returns what `dailyscout impact` prints, framed as data, per `@AC-coverage-10`
- [ ] It calls no model and changes nothing, pinned by a test

**Do Not:** return a stake's `about` or `depends_on`.

---

### TASK-125: Measure impact judgements

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0034 (Compliance: `scripts/eval_impact.py`); ADR-0021's method |
| **ADR Reference** | ADR-0034, ADR-0021 |
| **Milestone** | 13 |
| **Priority** | P1 |
| **Effort** | M |
| **Blocked By** | TASK-112, TASK-113 |
| **Status** | To Do |

**Context:** Nobody knows yet how often a model misses an impact or raises a false one.

**Acceptance Criteria:**
- [ ] `scripts/eval_impact.py` runs marking and judging over invented, labelled stakes and articles and reports missed impacts and false alarms per model
- [ ] It runs by hand and never in CI; its scoring code is tested offline, and the fixture names no real person, organisation or project

**Do Not:** publish a figure that no recorded run supports.

---

### TASK-126: Document stakes, alerts and coverage

| Field | Value |
|-------|-------|
| **Spec Reference** | ADR-0034, ADR-0035, ADR-0036; the guides and references |
| **ADR Reference** | ADR-0034, ADR-0035, ADR-0036 |
| **Milestone** | 13 |
| **Priority** | P1 |
| **Effort** | M |
| **Blocked By** | TASK-117, TASK-119, TASK-121, TASK-122, TASK-123, TASK-124 |
| **Status** | To Do |

**Context:** A reader should get from install to a first alert by following one guide.

**Acceptance Criteria:**
- [ ] A guide covers declaring stakes, what is sent to the model provider and shown where messages arrive, hourly runs with one digest, alerts and their limit, what silence means, and what it costs
- [ ] The configuration and CLI references, How it works, the README, a diagram drawn from `docs/diagrams/`, and the CHANGELOG are updated

**Do Not:** claim to be better than another assistant.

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
    T054["TASK-054<br/>Schedule settings"] --> T055["TASK-055<br/>When due"]
    T055 --> T058["TASK-058<br/>Collect and deliver"]
    T056["TASK-056<br/>Store v3"] --> T058
    T057["TASK-057<br/>Period titles"] --> T058
    T055 --> T059["TASK-059<br/>check schedule"]
    T056 --> T059
    T056 --> T060["TASK-060<br/>Report collected"]
    T058 --> T061["TASK-061<br/>Schedule docs"]
    T059 --> T061
    T060 --> T061
    T063["TASK-063<br/>prices"] --> T064["TASK-064<br/>Cost lines"]
    T056 --> T065["TASK-065<br/>Ledger v4"]
    T064 --> T066["TASK-066<br/>cost command"]
    T065 --> T066
    T066 --> T067["TASK-067<br/>Cost docs"]
    T069["TASK-069<br/>Feed text"] --> T070["TASK-070<br/>Store text v5"]
    T070 --> T071["TASK-071<br/>report --with-text"]
    T069 --> T072["TASK-072<br/>Substack login"]
    T073["TASK-073<br/>YouTube settings"] --> T075["TASK-075<br/>Watch videos"]
    T074["TASK-074<br/>describe_video"] --> T075
    T076["TASK-076<br/>discover"]
    T071 --> T077["TASK-077<br/>Source docs"]
    T072 --> T077
    T075 --> T077
    T076 --> T077
    T079["TASK-079<br/>X settings"] --> T080["TASK-080<br/>Source spend v6"]
    T079 --> T081["TASK-081<br/>X source"]
    T080 --> T081
    T081 --> T082["TASK-082<br/>discover X"]
    T081 --> T083["TASK-083<br/>X docs"]
    T082 --> T083
    T085["TASK-085<br/>Read and match"] --> T086["TASK-086<br/>prices suggest"]
    T086 --> T087["TASK-087<br/>Price docs"]
    T091["TASK-091<br/>Paper catalog"] --> T092["TASK-092<br/>papers settings"]
    T092 --> T093["TASK-093<br/>papers source"]
    T093 --> T094["TASK-094<br/>Bound and limits"]
    T094 --> T095["TASK-095<br/>Paper docs"]
    T097["TASK-097<br/>Store v7"] --> T098["TASK-098<br/>kb_scope"]
    T097 --> T099["TASK-099<br/>Topics and places"]
    T099 --> T100["TASK-100<br/>Topic and area pages"]
    T099 --> T101["TASK-101<br/>kb trends"]
    T099 --> T102["TASK-102<br/>Plan the question"]
    T102 --> T103["TASK-103<br/>Selection and figures"]
    T103 --> T104["TASK-104<br/>Sections and suggestions"]
    T105["TASK-105<br/>Feed collections"] --> T106["TASK-106<br/>Three collections"]
    T108["TASK-108<br/>Feed dates"] --> T106
    T098 --> T107["TASK-107<br/>Research docs"]
    T100 --> T107
    T101 --> T107
    T104 --> T107
    T106 --> T107
    T111["TASK-111<br/>stakes setting"] --> T112["TASK-112<br/>Mark in scoring"]
    T111 --> T113["TASK-113<br/>assess_impact"]
    T110["TASK-110<br/>Store v8"] --> T114["TASK-114<br/>Impacts in a run"]
    T112 --> T114
    T113 --> T114
    T114 --> T116["TASK-116<br/>Impacts in digest"]
    T115["TASK-115<br/>Briefing"] --> T116
    T116 --> T117["TASK-117<br/>Alerts"]
    T110 --> T119["TASK-119<br/>Scored once"]
    T112 --> T119
    T118["TASK-118<br/>once-daily"] --> T119
    T116 --> T121["TASK-121<br/>Coverage"]
    T118 --> T121
    T120["TASK-120<br/>checks()"] --> T121
    T114 --> T122["TASK-122<br/>impact command"]
    T121 --> T122
    T114 --> T123["TASK-123<br/>Stakes in kb"]
    T122 --> T124["TASK-124<br/>MCP impact"]
    T112 --> T125["TASK-125<br/>Evaluation"]
    T113 --> T125
    T117 --> T126["TASK-126<br/>Impact docs"]
    T119 --> T126
    T121 --> T126
    T122 --> T126
    T123 --> T126
    T124 --> T126
```

TASK-006 and TASK-007 are independent of the registry chain and can run alongside it.
TASK-008 and TASK-009 have no blockers at all and can start immediately — both are
prerequisites the ADR-first and behaviour-first rules impose, not consequences of code.

## Backlog Status Summary

| Status | Count |
| --- | --- |
| To Do | 17 |
| In Progress | 0 |
| Done | 92 |
| Blocked | 0 |

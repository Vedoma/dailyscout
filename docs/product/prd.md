# Product Requirements Document: Daily Scout

**Version:** 1.8 | **Status:** Draft | **Last Updated:** 2026-12-30
**Brief Reference:** [docs/product/brief.md](./brief.md) | **Author:** Vedoma

> **Scope (C11).** The Apache 2.0 core only. Hosting, multi-tenancy and commercial
> extensions are out of scope for this repository.
>
> **Brownfield.** Requirements marked **SHIPPED** already exist at v0.4.0 and are specified
> in [`technical-spec.md`](../spec/technical-spec.md); they are restated here so the PRD is
> a complete picture rather than a diff. Everything else is new work, delivered as
> `CHANGE-NNNN` deltas.
>
> Four of the brief's five open questions were resolved on 2026-09-08 and are folded in
> below. The fifth — how relevance improvement is measured — was resolved on 2026-11-29 by
> ADR-0021: an opt-in, labelled evaluation (Objective 3, US-004).

## 1. Objectives & Success Metrics

| Objective | KPI | Target | Measurement Method |
| --- | --- | --- | --- |
| Stop re-delivering known articles | Duplicate rate across consecutive overlapping runs | 0 | Automated test over two runs sharing a window |
| Make a period reportable | Report over an arbitrary past window without re-fetching | Supported | Acceptance scenario |
| Tie relevance to the reader | Precision@5 of scoring with a profile, against the same scoring with none | Higher than the baseline for every evaluation profile | `scripts/eval_relevance.py` over the labelled fixture in `evals/relevance/`, run by hand (ADR-0021) |
| Keep claims checkable | Delivered assertions carrying a source link | 100% | Snapshot + unit tests over rendered output |
| Keep answers true to their sources | Share of `kb ask`'s sentences that their cited articles support; share of unanswerable questions declined <!-- AMENDED: AMEND-2026-12-30-04 --> | None until a first result is recorded, by a judge checked against a person's labels | `scripts/eval_citations.py` over the fixture in `evals/citations/`, run by hand (ADR-0037) |
| Stay self-hostable | Install → first digest without editing source | Achievable | Manual walkthrough on a clean environment |
| Stay extensible | Adapter added from a separate package | Supported | Integration test using an out-of-tree package |

## 2. User Personas

### 2.1 The sector watcher (primary)

Accountable for knowing a defined area. Runs the tool themselves, supplies their own LLM
credentials, curates their own sources. Technical enough for a CLI and a JSON config.
Values verifiability: wants to click through to the source, not trust a summary.

### 2.2 The small team (secondary)

Several people sharing a sector interest, consuming output in an existing channel. Want a
shared accumulating picture rather than personal feeds. No dedicated analyst.

**Bounded to shared delivery.** One configuration, one stated context, one digest reaching
everyone. The core holds no per-user state, accounts, or per-member preferences — that is
the boundary the shipped chat adapters already describe, and requirements below must not
assume more.

## 3. Functional Requirements

### 3.1 Source ingestion

#### User Stories

- **US-001** — As a sector watcher, I want to collect articles from sources I choose, so
  that coverage reflects my judgement about what matters. **SHIPPED**
- **US-002** — As a sector watcher, I want to add a source type the project does not ship,
  without forking it.

#### Acceptance Criteria — US-001
- Sources are declared in configuration, not in code.
- A source that fails does not abort the run; remaining sources are still collected.
- Articles duplicated across sources within a run are collected once.
- **Gap at v0.4.0:** the source *type* is hard-coded. Selecting one requires editing
  `pipeline.py` (technical-spec §2.3). ADR-0010 resolves this.

#### Acceptance Criteria — US-002
- A separate installable package can contribute a source adapter through the documented
  entry point (ADR-0010).
- An unknown source name fails with an error naming the valid options, rather than silently
  falling back to a default.
- **No additional first-party source type is committed to at this stage.** The registry is
  the deliverable; which adapter follows is left to demonstrated demand, and may come from
  a contributor rather than from this project. Full-article fetching is tracked separately
  as a quality concern (§3.2), not as a source type.

### 3.2 Relevance and interpretation

#### User Stories

- **US-003** — As a sector watcher, I want articles scored and filtered, so that I read a
  shortlist rather than everything. **SHIPPED**
- **US-004** — As a sector watcher, I want to describe my situation once, so that output is
  judged against *my* context rather than general interest.
- **US-005** — As a sector watcher, I want to know why something was surfaced, so that I can
  calibrate my trust in the ranking.

#### Acceptance Criteria — US-003
- Each article receives a score and a category; those below a configured threshold are
  excluded. `@AC-digest-2`
- Output is capped at a configured maximum and ordered by descending relevance.
  `@AC-digest-3`

#### Acceptance Criteria — US-004
- The user can supply a persistent description of their situation. **SHIPPED** in M3 as
  `profile` (ADR-0013).
- That description is what articles are judged against: every field reaches the scoring
  prompt. **SHIPPED** and tested. Whether it *demonstrably changes scoring* for the same
  articles is a property of the model's output, which nothing yet measures — see below.
- The described situation is versioned with the configuration, so a change in output can be
  traced to a change in context. **SHIPPED**: the profile lives in the config file.
- Relevance quality is measured by an opt-in evaluation (ADR-0021): precision@5 with each
  of two contrasting profiles must beat the same scoring without a profile. **Method
  SHIPPED**; the result is reported when measured against a real model.

#### Acceptance Criteria — US-005
- The reasoning behind a selection is retained, and **shown in period reports**. **SHIPPED**
  in M3.
- Surfaced in reports, not in chat digests — **decided** in ADR-0013: a report is read
  deliberately, a digest is skimmed, and adding it to digests would change every delivery
  payload. Reasoning in digests remains possible as a later, opt-in change.

### 3.3 Memory

#### User Stories

- **US-006** — As a sector watcher, I want the tool to remember what it has already shown me,
  so that I am not shown it again.
- **US-007** — As a sector watcher, I want to ask what happened over a past period, so that I
  can see change rather than only the last day.

#### Acceptance Criteria — US-006
- An article delivered in one run is not delivered again in a later run whose window
  overlaps. This directly changes pinned behaviour `@AC-digest-8`, which currently records
  the opposite as accepted.
- Retention is bounded, defaulting to **365 days** (90 until ADR-0027 kept text for a year),
  and the bound is user-configurable.
  Chosen to cover monthly and quarterly reporting while keeping a self-hosted store small;
  a shorter default would undercut the trend reporting that motivates memory in the first
  place.

#### Acceptance Criteria — US-007
- A report can be produced over an arbitrary past window from stored data alone, with no
  re-fetching.
- The report is reproducible: the same window over unchanged data yields the same content.
- Producing a report never mutates stored articles.

### 3.4 Delivery

#### User Stories

- **US-008** — As a team member, I want output in a channel we already use. **SHIPPED**
- **US-009** — As a reader, I want every claim to link its source, so that I can verify it.
  **SHIPPED**

#### Acceptance Criteria — US-008
- At least one chat destination and one email destination are supported. **SHIPPED**
- A delivery failure is reported as a failed run, not a silent success. **SHIPPED**
- **Gap at v0.4.0:** an article whose category is unrecognised is dropped from the rendered
  body while still counted in the Slack footer (technical-spec §9.10).

#### Acceptance Criteria — US-009
- Every delivered article links its source in every delivery format. `@AC-digest-4`
  **SHIPPED**
- Rendered output is legible without colour or rich formatting (C6), and untrusted content
  is escaped before rendering: the email HTML part since #131, Slack, Teams, Google Chat
  and the period report since #252 (ADR-0019).

### 3.5 Operation

#### User Stories

- **US-010** — As a self-hoster, I want to preview a run without delivering it. **SHIPPED**
  (`@AC-digest-5`)
- **US-011** — As a self-hoster, I want a misconfiguration to fail immediately and say what
  is wrong.

#### Acceptance Criteria — US-011
- An unrecognised adapter name fails with the valid options listed, rather than silently
  using a default (ADR-0010; currently a silent fallback, technical-spec §2.4).
- Configuration is validated before any network call, and errors name the offending key
  (issues #66, #67).
- A missing credential fails before fetching rather than after. **SHIPPED**

### 3.6 What affects the reader

- **US-012** — As a sector watcher, I want to be notified when something individually
  significant happens, rather than waiting for the next report. **SHIPPED** (CHANGE-0018)

  Deferred until "significant" had a defensible definition. It has one since
  [`brief-impact.md`](./brief-impact.md): a confirmed, direct impact on something the reader
  has declared to be at stake (ADR-0034, ADR-0035).

#### Acceptance Criteria — US-012
- Only a direct impact whose quote code found in the article interrupts, at most
  `alerts.max_per_day` times in 24 hours, and it is told once. `@AC-alert-1` … `@AC-alert-6`
  **SHIPPED**
- Silence can be relied on: every digest says what was checked, and a run that could not
  look says so. `@AC-coverage-1` … `@AC-coverage-3` **SHIPPED**
- How well a model judges is measured by hand (`scripts/eval_impact.py`). No result is
  recorded yet, so no target is set.

## 4. Non-Functional Requirements

| ID | Requirement | Measurement |
| --- | --- | --- |
| NFR-001 | A run must not be able to hang indefinitely on an unresponsive source | Every network call carries a timeout: feeds (with a 30-second overall deadline), webhooks and SMTP at 30 seconds, LLM requests at 600 (LiteLLM 6000) — technical-spec §2.3–§2.5 |
| NFR-002 | Credentials come only from the environment, never from config or code | C7; Bandit in CI |
| NFR-003 | Untrusted source content must not be rendered unescaped | Tests over rendered output |
| NFR-004 | Installing the package must be sufficient to run it | Wheel install test (fixed in #129) |
| NFR-005 | Selecting one LLM provider must not require another provider's SDK | Lazy registration (ADR-0010) |
| NFR-006 | Test coverage stays at or above 80% | CI gate |
| NFR-007 | Stored data remains inspectable and portable, not locked in an opaque format | C9; format decided by ADR |
| NFR-008 | [OPEN - REQUIRES INPUT] Acceptable runtime and per-run LLM cost — measured since ADR-0020, costed from the reader's prices since ADR-0026, target pending data | technical-spec §6: each run logs its duration, its calls and tokens per model and, with `prices`, its cost; `dailyscout cost` totals a period |
| NFR-009 | Stored history is pruned to the retention bound automatically, so an unattended install does not grow without limit. **Exception (ADR-0023):** the knowledge base's records (`kb_*` tables) are not pruned, so citations outlive history; they grow by a few rows per delivered article, about 10,000 a year at default settings | Test over a store containing records older than the bound; a test that pruning leaves the `kb_*` rows intact |

## 5. Constraints & Assumptions

### Constraints

- Apache 2.0; no dependency incompatible with it (ADR-0001).
- Python ≥ 3.11; single-tenant; CLI-first.
- LLM access is user-supplied — the project ships no keys and assumes no provider.
- Additional runtime dependencies need justification; artifacts stay plain and portable (C9).
- Accepted ADRs are immutable; changed decisions supersede (C4).

### Assumptions

- Users will describe their context once to get better output. [INFERRED - CONFIRM]
- Self-hosting is a preference, not merely a cost decision. [INFERRED - CONFIRM]
- RSS remains a sufficient primary source type for the near term. **Confirmed 2026-09-08**:
  the registry ships first and demand decides the next adapter.

## 6. Dependencies

- LLM provider APIs (Anthropic core; OpenAI, Gemini, LiteLLM optional).
- Destination platforms: Slack, Teams, Google Chat webhooks; SMTP.
- Public RSS feeds — outside the project's control, and a source of both instability and
  untrusted input.
- ADR-0010's registry is a prerequisite for US-002 and US-011.

## 7. Out of Scope

As the brief: no general assistant capabilities, no hosted service, no multi-tenancy, no web
UI, no crawling beyond declared sources, no autonomous action on the user's behalf, and no
per-user state — teams share one configuration. Nothing here describes or plans a commercial product built on this core
(C11).

## 8. Revision History

| Version | Date | Change |
| --- | --- | --- |
| 1.0 | 2026-09-08 | Initial PRD. Restates shipped behaviour and frames the memory and interpretation work. Four brief-level questions resolved (team persona bounded to shared delivery, report before alerts, 90-day retention default, registry before new source types); relevance measurement remains open. |
| 1.1 | 2026-11-29 | AMEND-2026-11-29-03: US-009 and NFR-003 record that every output escapes untrusted content (#252); until then only the email HTML part did. |
| 1.2 | 2026-11-29 | AMEND-2026-11-29-05: NFR-008 is measured (ADR-0020, #258); its target stays open until real runs exist. |
| 1.3 | 2026-11-29 | AMEND-2026-11-29-06: Objective 3 and US-004 gain a method and a target (ADR-0021, #261); brief Q1 resolved. |
| 1.4 | 2026-11-30 | AMEND-2026-11-30-06: NFR-009 records the knowledge base's exception to pruning (ADR-0023, CHANGE-0008). |
| 1.6 | 2026-12-04 | AMEND-2026-12-04-07: US-006's retention default is 365 days (ADR-0027, CHANGE-0012). |
| 1.5 | 2026-12-04 | AMEND-2026-12-04-05: NFR-008 is costed from the reader's prices (ADR-0026, CHANGE-0011); its target stays open. |
| 1.7 | 2026-12-30 | AMEND-2026-12-30-02: US-012 is delivered (ADR-0034 to ADR-0036, CHANGE-0018); alerting is no longer out of scope. |
| 1.8 | 2026-12-30 | AMEND-2026-12-30-04: §1 gains an objective for the answers of `kb ask`, with its method and no target yet (ADR-0037, #642). |

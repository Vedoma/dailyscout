# Milestones: Daily Scout

**Spec Version:** 1.0 | **Last Updated:** 2026-09-09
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

Beyond M3 the brief describes an accumulating knowledge base. It is **deliberately not
planned here**: it depends on what M1–M3 reveal about how the stored data is actually used,
and planning it now would be inventing detail. It is a direction, not a milestone.

## Milestone 0 — Extensibility and honest failure

**Spec sections:** §2.2 (Configuration), §2.3 (Source adapter), §2.4 (LLM adapters), §3.4 (Registration)
**Depends on:** ADR-0010 (accepted)
**Exit criteria:** an adapter shipped in a separate package is selectable by name; an
unrecognised adapter name or malformed config fails before any network call, naming what is
wrong; no `if/elif` dispatch remains in `pipeline.py`.

### Deliverables

- [ ] Registry with lazy built-in registration and entry-point discovery (ADR-0010)
- [ ] LLM, delivery and source adapters resolved through it
- [ ] Source selectable by config for the first time
- [ ] Typed configuration with validation, and a command to check a config file
- [ ] Unknown-name failures that list the valid options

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

- [ ] Acceptance scenarios for memory behaviour, authored **before** implementation (C10)
- [ ] Storage decision recorded as an ADR — engine, schema, and the interface that keeps it swappable
- [ ] Article store persisting each run
- [ ] Cross-run deduplication replacing today's per-invocation sets
- [ ] Retention with automatic pruning, defaulting to 90 days
- [ ] Revision of `@AC-digest-8`, which currently pins cross-run repetition as accepted

**Why it is the pivot:** without persistence, no report can span a period and nothing
accumulates. Everything after this milestone reads what it writes.

## Milestone 2 — Period reports

**Spec sections:** §2.6 (Orchestration), §4
**Depends on:** M1
**Exit criteria:** a report over an arbitrary past window is produced from stored data with
no re-fetching; the same window over unchanged data produces the same report; producing one
never mutates stored articles.

### Deliverables

- [ ] Acceptance scenarios for reporting, authored before implementation
- [ ] A reporting mode distinct from the daily digest
- [ ] Window selection over stored data
- [ ] Long-form rendering — existing formatters are tuned for short posts

## Milestone 3 — Reader context

**Spec sections:** §2.4 (LLM adapters)
**Depends on:** M0; benefits from M1 but does not require it
**Exit criteria:** a user-supplied description of their situation demonstrably changes which
articles survive filtering and how they are framed; the description is versioned with the
configuration so an output change can be traced to a context change.

### Deliverables

- [ ] Acceptance scenarios for context-driven relevance
- [ ] A structured, persistent description of the reader's situation, replacing today's loose `user_context`
- [ ] Scoring and framing that consume it
- [ ] A decision on whether selection reasoning is surfaced in delivered output

**Open:** how relevance improvement is measured is unresolved (PRD Objective 3, US-004).
The milestone can ship without a metric, but its success cannot be *claimed* without one.

## Critical Path

```
M0 (registry + config) ──▶ M1 (memory) ──▶ M2 (reports)
                       └─▶ M3 (context)
```

M3 depends only on M0, so it can run in parallel with M1 if there is capacity. M2 is the only
milestone with a hard upstream dependency on M1.

## Risk Register

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Storage choice proves wrong later | High — migrating a live store is expensive | Record the decision as an ADR and keep the store behind an interface from the first commit |
| The registry breaks optional extras | High — a wrong move here breaks installs without extras | ADR-0010's lazy registration exists for exactly this; a test must assert an unselected adapter's module is never imported |
| Unknown-name errors break existing configs | Medium — a typo that silently worked will now fail | Intended, but it is a breaking change and needs a changelog entry, not a quiet ship |
| Scope drift toward a knowledge base | Medium — the interesting work is always the next thing | Nothing beyond M3 is planned; M1–M3 must ship before that direction is decomposed |
| Growth of an unattended store | Low — bounded by retention | NFR-009 requires automatic pruning, tested |

## Decisions Required Before Each Milestone

| Milestone | Decision | Status |
| --- | --- | --- |
| M0 | Registry and entry-point design | **Decided** — ADR-0010 |
| M1 | Storage engine, schema, retention mechanics | **Required** — ADR needed before implementation |
| M2 | Report format and rendering for long-form output | Required before M2 tasks are decomposed |
| M3 | Structure of the reader's stated situation — a public config contract | Required — ADR |
| M3 | How relevance improvement is measured | **Open** — PRD Objective 3 |

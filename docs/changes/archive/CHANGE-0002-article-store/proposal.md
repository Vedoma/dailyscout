# CHANGE-0002: Persist articles across runs

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-09-12

## Why

The living spec records that Daily Scout keeps no state between runs: deduplication sets live
for one invocation (§2.3), there is no persistence of any kind (§4), and the same article is
re-delivered across overlapping windows — pinned as `@AC-digest-8`.

PRD **US-006** requires that an article delivered once is not delivered again, and **US-007**
requires reporting over a past period, which is impossible without retained history. The
product brief names this as one of the two structural limits that make the tool "pleasant but
replaceable".

This is milestone M1, the pivot the rest of the plan reads from: M2 (period reports) consumes
what this writes.

## Scope

**In scope**

- An `ArticleStore` interface and a SQLite implementation (ADR-0011).
- Recording each run and the articles it delivered, with scores and summaries.
- Cross-run deduplication replacing today's per-invocation sets.
- Retention with automatic pruning, defaulting to 90 days.
- Configuration keys for the store location and the retention bound.
- A scheduled-run recipe that persists the store between invocations.

**Explicitly not in scope**

- **No reporting or querying surface.** Reading history back is M2. This change writes and
  prunes; a `report` command would be spec overreach (C2).
- **No change to what is delivered**, beyond not repeating an article. Ranking, scoring,
  summarising and every rendered payload are untouched — the delivery snapshots must not
  need regenerating.
- **No migration framework.** There is no deployed schema to migrate from; a schema version
  is recorded so a later change has somewhere to stand.
- **No semantic or fuzzy deduplication.** Exact link and normalised title only, as today.

## Affected spec sections

- `docs/spec/technical-spec.md` §2.3, §2.6, §4, §7
- `docs/spec/data-model.md` §1, §2, §3, §5, §6, §7
- `docs/spec/api-contracts.md` §2 (configuration schema)
- `docs/spec/behavior/digest-run.feature` — `@AC-digest-8` superseded
- `docs/plan/backlog.md` — TASK-008 … TASK-013

## Rollout / risk

**Behaviour change, by design.** After this lands, a run delivers only what it has not
delivered before. A user accustomed to seeing the same story twice will notice — that is the
requirement, and it belongs in the CHANGELOG in those terms.

**The risk that matters** is treating *fetched* as *seen*. If an article is recorded before
delivery succeeds, a failed delivery silently loses stories nobody read — worse than the
duplicate this change exists to remove. `@AC-memory-2` pins the correct behaviour and must be
verified, not assumed.

**A new failure mode:** an unwritable or locked store can fail a run that previously had
nothing to fail on. `@AC-memory-8` requires it to fail loudly and name the store, rather than
continuing statelessly and presenting as a deduplication bug.

**Reversibility.** The store is additive: deleting the file returns the tool to its current
behaviour, and a first run on an empty store is required to behave exactly as today
(`@AC-memory-3`). Reverting the code needs no data migration. The delivery snapshots are the
tripwire for accidental blast radius, as in CHANGE-0001.

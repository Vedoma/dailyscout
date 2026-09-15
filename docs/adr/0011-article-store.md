---
status: 'accepted'
date: 2026-09-16
decision-makers: [akei9]
---

# ADR-0011: SQLite Article Store Behind a Swappable Interface

## Status history

- 2026-09-12 - proposed by @akei9
- 2026-09-16 - accepted by @akei9 (#149)

## Context

Daily Scout keeps **no state between runs** (technical-spec §1, §4). Deduplication sets live
for one invocation, so two runs over overlapping windows re-deliver the same article — a
limitation pinned as `@AC-digest-8` and contradicted by PRD US-006.

Nothing accumulates, so nothing can be reported on. The product brief identifies this as one
of the two structural limits that make the tool "pleasant but replaceable": *"a tool that
forgets everything between runs cannot answer any question about a trend."* Milestone M2
(period reports) reads what M1 writes; M3 benefits from it. This is the pivot the plan turns on.

Storage is also the decision a new contributor would most want explained, and the most
expensive to reverse once real data exists — a migration, not a refactor. It therefore clears
the ADR-first bar comfortably, and TASK-010 is blocked on this ADR being accepted.

Constraints the choice has to respect:

- **Self-hosted, single-tenant, CLI-first.** The typical deployment is one person or one
  small team running a container or a cron job. There is no server to administer and no
  appetite for one.
- **C9, plain and portable.** A user must be able to inspect and move their own data.
- **Minimal dependencies.** `anthropic`, `click`, `feedparser` and `requests` are the entire
  runtime set; adding to it needs justification.
- **NFR-009, bounded growth.** An unattended install must not grow without limit.
- **PRD retention default: 90 days, configurable.**

## Decision Drivers

- The store must not become a deployment prerequisite — `dailyscout run` must keep working
  with no setup step.
- Data must remain the user's: inspectable with ordinary tools, movable by copying.
- Query shape is modest: "have I delivered this link?", "what did I deliver between two
  dates?". This is not an analytics workload.
- The engine must be replaceable without rewriting the pipeline, because a downstream
  consumer may legitimately need a different backend.
- Concurrency is low: one scheduled run at a time. Designing for concurrent writers would be
  speculative.

## Considered Options

1. **SQLite via the standard library.** Zero new dependencies, a single file the user can
   copy or delete, real indexes and transactions, and `sqlite3` ships with Python. *Chosen.*

2. **JSON or JSONL files.** Simpler still and trivially inspectable, but every read loads the
   whole history, there is no index for "have I seen this link", and a crash mid-write can
   truncate the file. Retention pruning becomes a full rewrite. *Rejected*: the simplicity is
   real but it degrades exactly as history accumulates, which is the point of having it.

3. **PostgreSQL.** Correct for a multi-tenant hosted deployment and wrong here: it makes a
   server a prerequisite for a CLI tool, which contradicts the self-hosted, no-setup premise.
   *Rejected for the core*, and explicitly left available — see the interface below.

4. **An embedded key-value store (LMDB, and similar).** Fast and compact, but adds a
   dependency, stores opaque bytes rather than inspectable rows, and buys performance this
   workload does not need. *Rejected*: fails C9's portability intent for no benefit.

5. **A vector or document database.** Would serve semantic deduplication and the knowledge
   base the brief gestures at. *Rejected as premature*: M1 needs exact-match lookups, and
   choosing an engine for capabilities three milestones away would be designing against a
   guess. Revisit when M2/M3 produce evidence.

## Decision

**SQLite, through the standard library, behind an `ArticleStore` interface.**

The store is a single file, defaulting to a platform-appropriate user data directory and
overridable by configuration. It is created on first use; there is no setup step and no
migration command for a new install.

**The interface is the load-bearing part of this decision.** `ArticleStore` is an abstract
base class in the same spirit as the adapter ABCs, registered through the ADR-0010 registry
so a third party — or a downstream product with different scaling needs — can supply another
backend without forking. Concretely, the interface covers: recording a completed run,
recording delivered articles with their scores and summaries, asking whether a link has been
delivered, reading articles delivered within a window, and pruning past the retention bound.

**What is stored** is the `NewsArticle` shape already specified in data-model §2.1, plus the
run that delivered it and a timestamp. No new entity is introduced; this makes the existing
model durable rather than replacing it.

**Only delivered articles are recorded as seen** (`@AC-memory-2`). Recording at fetch time
would mean a failed delivery silently loses stories nobody read — a worse failure than a
duplicate.

**Retention defaults to 90 days**, is configurable, and is enforced automatically after a
successful run. A pruning failure is logged and does not fail the run (`@AC-memory-7`).

**A store that cannot be opened fails the run** with a message naming the store
(`@AC-memory-8`), rather than silently continuing statelessly — which would re-deliver
everything and present as a deduplication bug.

Schema versioning is recorded in the file from the first release, so a later change has
somewhere to stand. Migrations are out of scope for M1: there is no deployed schema to
migrate from, and inventing a framework before the second version exists would be speculative.

## Consequences

### Positive

- No new runtime dependency; `sqlite3` is in the standard library, honouring C9.
- One file, so backup is a copy and reset is a delete — and the user can open it with any
  SQLite tool to see exactly what the software knows about them.
- Indexed lookups keep deduplication constant-time as history grows, where a flat file degrades.
- Transactions mean an interrupted run cannot leave a half-written record.
- The interface keeps the engine replaceable, so this decision is not a one-way door.

### Negative

- **A new failure mode.** A locked or unwritable file can now fail a run that previously had
  nothing to fail on. Mitigated by `@AC-memory-8`'s explicit, named error.
- **Concurrent runs are not supported.** Two simultaneous runs against one store may contend;
  SQLite handles this with locking but the tool makes no guarantee. Acceptable for a scheduled
  single-tenant job, and worth stating rather than discovering.
- **The store holds article content**, so a user who deletes the file loses their history.
  Retention makes that loss bounded and expected rather than surprising.
- Schema changes will eventually need migrations. Deferred deliberately, not overlooked.

### Neutral

- `@AC-digest-8` no longer applies to any supported configuration; `@AC-memory-1` supersedes it.
- Whether a downstream consumer implements a different backend is out of scope here (C11).
  The extension point is defined; who uses it is not this repository's concern.

## Compliance

- [ ] `docs/spec/technical-spec.md` §4 and `docs/spec/data-model.md` updated to describe the
      store, its retention and its failure modes
- [ ] Enforcement mechanism: tests covering `@AC-memory-1` through `@AC-memory-8`, including
      that a first run on an empty store is unchanged and that pruning failure does not fail
      a run
- [x] `docs/adr/README.md` registry row added
- [ ] Store location and retention documented as configuration keys in `api-contracts.md` §2
- [ ] CHANGELOG entry noting that articles are no longer re-delivered across runs

## References

- Delivered through CHANGE-0002; implementation tasks TASK-010 … TASK-013
- Acceptance scenarios: `docs/spec/behavior/memory.feature` (`@AC-memory-1` … `@AC-memory-8`),
  authored before this ADR was written, per C10
- Supersedes no ADR. Builds on [ADR-0010](0010-plugin-registry.md), whose registry the store
  interface reuses
- PRD US-006, US-007, NFR-009; brief "It remembers"
- Constitution C9 (portability), C11 (core boundary)

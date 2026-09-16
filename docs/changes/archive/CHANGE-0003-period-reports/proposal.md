# CHANGE-0003: Period reports over stored history

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-09-16

## Why

CHANGE-0002 made Daily Scout remember what it delivered. Nothing yet reads that history back:
the store is written and pruned, and `delivered_between` exists but has no caller.

PRD **US-007** requires answering "what happened over this period" from stored data. The
product brief names it as what memory is *for* — a tool that accumulates history but cannot
report on it has paid the cost of persistence without collecting the benefit.

This is milestone M2, and the last milestone that reads only what earlier ones wrote.

## Scope

**In scope**

- A Markdown renderer producing one deterministic document from a list of articles (ADR-0012).
- A report builder resolving a window and reading it from the store.
- A `report` command printing to stdout.
- Making clear when a requested window reaches past the retention bound.

**Explicitly not in scope**

- **Sending reports to a chat platform.** ADR-0012 leaves this undecided deliberately; stdout
  pipes anywhere a user needs. Wiring delivery here would make M2 a delivery feature by
  accident, which `@AC-report-7` forbids.
- **No change to `DeliveryAdapter`.** ADR-0012 rejected extending it; the existing adapter
  contract tests must pass untouched.
- **No analysis, grouping by theme, or trend detection.** The report says what was delivered.
  Interpreting it against a reader's situation is M3.
- **No new storage or schema change.** The read path was specified in ADR-0011 precisely so
  this milestone would not reshape it.

## Affected spec sections

- `docs/spec/technical-spec.md` §2.1 (CLI), §2.7 (new: reporting)
- `docs/spec/api-contracts.md` §1 (CLI contract)
- `docs/plan/backlog.md` — TASK-016 … TASK-018

## Rollout / risk

**Purely additive.** No existing command changes behaviour, no rendered digest payload moves,
and the store gains no column. A user who never runs `report` sees nothing different.

**The risk worth naming** is the read path quietly becoming a write path. Reporting must not
mutate stored history (`@AC-report-4`): if it marked articles as reported, asking a question
would change the answer to the next one, and a digest run afterwards would deliver something
different because a report had been produced. The scenario pins it and a test must verify it
rather than assume it.

**A second, quieter risk:** a window exceeding the retention bound. Clamping silently is the
easy implementation and the wrong one — a 180-day report against 90-day retention would
understate the period and read as though the sector went quiet (`@AC-report-9`).

**Reversibility.** Removing the command removes the capability; nothing else depends on it and
no data migration is involved.

# CHANGE-0010: Collect every run, deliver on a schedule

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-12-03

## Why

The brief `docs/product/brief-social-sources.md` asks for news on the reader's schedule,
not every day, without losing what a digest leaves out (property 1, outcome 2, answer 4).
ADR-0025 designs it: every run collects, and the run that finds a delivery due delivers the
period. The scenarios in `docs/spec/behavior/scheduled-delivery.feature`
(`@AC-schedule-1` … `@AC-schedule-10`) were written first.

## Scope

**In scope**

- `delivery_schedule`, `delivery_weekday`, `delivery_day`, `collect_max_per_run`.
- Schedule arithmetic: the latest and next boundary, at 00:00 UTC.
- Collected articles and empty deliveries in the store (schema version 3), behind
  non-abstract `ArticleStore` methods.
- `DeliveryAdapter.format_period_message`, used by the four built-ins.
- Collecting every run and delivering when due.
- `check` shows the next delivery; `report` covers collected articles.
- Documentation and CHANGELOG.

**Explicitly not in scope**

- **Time zones** other than UTC.
- **Building the knowledge base from collected articles.**
- **A richer periodic report**, such as the magazine the brief defers.
- **A scheduler inside Daily Scout.**

## Affected spec sections

- `docs/spec/technical-spec.md` §2.1, §2.2, §2.3, §2.6, §4
- `docs/spec/api-contracts.md` §1, §2, §3.3, §3.5
- `docs/spec/data-model.md`
- `docs/plan/backlog.md` — TASK-054 … TASK-061

## Rollout / risk

**Additive for daily readers.** With no schedule set, nothing changes, including what is
stored. The schema moves to version 3 in place on first open.

**The risk worth naming** is a period lost between runs: a missed run, a failed delivery or
an empty week. ADR-0025's boundary rule, the empty delivery and recording only after
success exist for exactly that, and each has a scenario.

**Reversibility.** Setting the schedule back to `daily` restores the old rhythm; collected
articles stay in the store until pruned.

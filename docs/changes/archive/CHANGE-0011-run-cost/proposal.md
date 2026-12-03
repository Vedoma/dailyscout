# CHANGE-0011: What Daily Scout costs

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-12-03

## Why

The brief `docs/product/brief-social-sources.md` asks every run to state its cost and a
monthly figure to be visible (property 3, outcome 4). ADR-0026 designs it: prices from the
reader's configuration, tokens kept in a ledger and costed when read, and `dailyscout
cost`. The scenarios in `docs/spec/behavior/run-cost.feature` (`@AC-cost-1` …
`@AC-cost-6`) were written first.

## Scope

**In scope**

- `prices`, validated; `check` warns about unpriced configured models.
- Cost lines in the log of `run`, `kb build` and `kb ask`.
- The usage ledger (schema version 4), behind non-abstract `ArticleStore` methods.
- `dailyscout cost`.
- Documentation and CHANGELOG.

**Explicitly not in scope**

- **A bundled or fetched price table.**
- **Paid sources' units**, which arrive with X (ADR-0028).
- **Spending caps**, likewise.
- **Counting `kb serve`**, which stays read-only.

## Affected spec sections

- `docs/spec/technical-spec.md` §2.1, §2.2, §4, §6, the knowledge-base section
- `docs/spec/api-contracts.md` §1, §2, §3.5
- `docs/spec/data-model.md`
- `docs/plan/backlog.md` — TASK-063 … TASK-067

## Rollout / risk

**Additive.** Without `prices`, runs report tokens and "no price", as today. The schema
moves to version 4 in place on first open.

**The risk worth naming** is a stated cost the reader trusts but that is wrong. No price is
ever invented, an unpriced model is named, and costs are recomputed from kept tokens.

**Reversibility.** Removing `prices` removes the cost lines; the ledger is pruned with
history.

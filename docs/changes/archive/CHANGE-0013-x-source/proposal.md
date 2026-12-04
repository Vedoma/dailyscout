# CHANGE-0013: X as a source

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-12-04

## Why

The brief `docs/product/brief-social-sources.md` names X as the platform the reader most wants
to stop opening, to be read through the official pay-per-use API with the reader's own key
and a monthly spending cap (answer 1). ADR-0028 designs it: accounts kept by id, posts in
the run's window, reads bounded per run and by a budget computed from the usage ledger. The
scenarios in `docs/spec/behavior/x-source.feature` (`@AC-x-1` … `@AC-x-9`) were written
first.

## Scope

**In scope**

- `x` and `prices.sources`, validated.
- `SourceAdapter.usage` and `set_budget`; budgets from the ledger; source entries in the
  ledger (schema version 6) and in `dailyscout cost`.
- The `x` source over API v2 with `X_BEARER_TOKEN`.
- `discover` for X profiles.
- Documentation and CHANGELOG.

**Explicitly not in scope**

- **Lists, search or the home timeline.**
- **Grok, scraping, or any unofficial API.**
- **Tracking each account's last post id**: sources stay stateless.

## Affected spec sections

- `docs/spec/technical-spec.md` §2.1, §2.2, §2.3, §2.6, §4.3, §5, §6, §7, §8
- `docs/spec/api-contracts.md` §1, §2, §3.1, §3.4, §3.5
- `docs/spec/data-model.md`
- `docs/plan/backlog.md` — TASK-079 … TASK-083

## Rollout / risk

**Additive.** Nothing changes unless `x` is listed in `source`. The schema moves to version 6
in place.

**The risk worth naming** is money spent before relevance is known: every post in the window
is a paid read. `max_posts_per_run`, the monthly budget and X's prepaid credits bound it, and
every read is logged and kept.

**Reversibility.** Removing `x` from `source` stops all reads.

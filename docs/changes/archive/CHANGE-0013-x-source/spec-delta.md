# Spec delta - CHANGE-0013

The decision is ADR-0028; this records where it lands in the living spec.

## ADDED - §2.3 Sources: the `x` source

API v2 with an app-only bearer token; posts per account since `hours_back`; replies and
reposts excluded by default; bounded per run and by budget; failures end X's part only.

## MODIFIED - §2.2 Configuration; api-contracts §2

**After:** `x` (`accounts`, `include_replies`, `include_reposts`, `max_posts_per_run`,
`monthly_budget`); `prices.sources`.

## MODIFIED - §2.6 Orchestration; api-contracts §3.1

**After:** `SourceAdapter.usage()` and `set_budget()`; budgets passed before fetching, units
logged, costed and kept after.

## MODIFIED - §4.3; data-model; api-contracts §3.5

**After:** schema version 6: ledger entries have a kind (`model` or `source`) and a unit.

## MODIFIED - §2.1 CLI; api-contracts §1

**After:** `cost` lists sources; `discover` looks up X profiles.

## MODIFIED - §5, §7, §8

**After:** posts are untrusted content; `X_BEARER_TOKEN`; the X API.

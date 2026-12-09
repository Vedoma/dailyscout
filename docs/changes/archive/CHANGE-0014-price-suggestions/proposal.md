# CHANGE-0014: Suggested prices

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-12-09

## Why

ADR-0026 has the reader set every price, and names the cost of that itself: someone must
look the prices up, because no provider publishes per-token prices through an API.
ADR-0029 adds `dailyscout prices suggest`, which reads LiteLLM's community price list on
request and prints a `prices` block to paste. The scenarios in
`docs/spec/behavior/price-suggestions.feature` (`@AC-prices-1` … `@AC-prices-5`) were
written first.

## Scope

**In scope**

- Reading the list with a timeout, as untrusted JSON, and matching each configured model
  to its provider's entry.
- `dailyscout prices suggest`: the block, the source and time, unknown models, differing
  prices and long-context tiers.
- Documentation and CHANGELOG.

**Explicitly not in scope**

- **Writing the configuration**, or any option to.
- **Caching the list**, or reading it from any other command.
- **Source prices** (`prices.sources`): the list has none for X.
- **Long-context, cached-input or batch prices**: `prices` has no place for them
  (ADR-0026).

## Affected spec sections

- `docs/spec/technical-spec.md` §2.1, §6, §8
- `docs/spec/api-contracts.md` §1
- `docs/plan/backlog.md` — TASK-085 … TASK-087

## Rollout / risk

**Additive.** A new command; nothing else changes, and runs still make no request for
prices.

**The risk worth naming** is a third party's late or wrong figure pasted without a check.
The output names the list and when it was read, and asks the reader to check it against
the provider's page.

**Reversibility.** Not running the command leaves everything as before.

---
status: 'accepted'
date: 2026-12-03
decision-makers: [akei9]
---

# ADR-0026: What Daily Scout Costs — Reader's Prices, a Usage Ledger and `dailyscout cost`

## Status history

- 2026-12-03 - proposed by @akei9
- 2026-12-03 - accepted by @akei9 (#325)

## Context

ADR-0020 made every run log its model calls and tokens per model. It deliberately stopped
short of money: prices differ by provider, model and contract, and change without notice,
so a price table shipped in the package would be wrong by the time anyone read it. The
reader was left to price the tokens.

The accepted brief `docs/product/brief-social-sources.md` now asks for the money: every
run should state what it cost, and a monthly figure should be visible (property 3,
outcome 4). Two later changes make this more pressing:

- **Collecting on a schedule (ADR-0025)** summarises more articles per run.
- **The X API (a later milestone)** is the first source that costs money with no model
  behind it.

The scenarios in `docs/spec/behavior/run-cost.feature` (`@AC-cost-1` … `@AC-cost-6`)
were written first. Today, usage lives only in each run's log, so no period total can be
computed after the fact.

## Decision Drivers

- No price Daily Scout states may be one it guessed. ADR-0020's reasoning still holds.
- Cost must survive price changes without rewriting what was recorded.
- A failure to keep usage must never cost the reader a digest, as with pruning
  (`@AC-memory-7`).
- The reader's agent should be able to set prices up without reading code.

## Considered Options

1. **A price table bundled with the package.** Rejected: it is stale between releases, and
   it would be wrong for any negotiated or regional price.
2. **Prices fetched from a pricing service at run time.** Rejected: a network dependency
   and a third party for every run, to say nothing of their accuracy.
3. **Prices from the reader's configuration, tokens kept in the store** (chosen).

## Decision

### Prices come from configuration

```json
"prices": {
  "currency": "USD",
  "models": {
    "claude-sonnet-4-20250514": {"input": 3.00, "output": 15.00}
  }
}
```

- **Model prices** are per million tokens, keyed by the model name exactly as the log
  reports it.
- **`currency`** is a label only, three letters, `"USD"` by default. Nothing is converted.
- **Paid sources** add their own entries under `prices.sources` in their milestone,
  priced per unit. The X API's is per post read.
- **A model with no price** is reported with its tokens and named as unpriced, never
  costed at zero (`@AC-cost-2`).
- **`dailyscout check`** validates `prices`, and warns about each configured model,
  `model`, `model_filter` and `model_summarize`, that has no price.

### Every run states its cost

After ADR-0020's usage lines, a run logs one cost line per priced model and a total, for
example:

```
LLM cost: claude-sonnet-4-20250514 — $0.0412
Run cost: $0.0412 USD (unpriced: gpt-x)
```

`kb build` and `kb ask` log the same lines (`@AC-cost-1`).

### Usage is kept in a ledger, and costed when read

Every command that calls a model appends what it used to a **usage ledger in the store**:
`run`, `kb build` and `kb ask`. Each entry holds when it was recorded, the command, the
model, the calls, the input and output tokens, and the calls without counts.

- **Tokens are kept, not money.** A period is costed at the prices configured when it is
  read, so a price correction applies to past usage. The tokens never change
  (`@AC-cost-5`).
- **Keeping usage is housekeeping.** It is written after delivery, and a failure is
  logged as a warning and the run still succeeds (`@AC-cost-6`).
- **`kb serve` keeps nothing.** ADR-0024 makes the MCP server read-only by construction,
  and that guarantee is worth more than counting its `ask` calls. They are logged to
  stderr as before.
- **`kb ask` now writes**, but only this ledger. ADR-0024's "asking writes nothing" is
  narrowed to "asking changes no article, citation, page or note".
- **Ledger entries are pruned** by `retention_days`, like delivered history.

### `dailyscout cost`

```
dailyscout cost [--since 30d] [--config PATH]
```

It prints, as plain text:
- the period, and the total;
- per model: calls, input and output tokens, and cost or "no price";
- per command: run, kb build, kb ask;
- the average cost per day, over the days from the first entry in the window to now, and
  a 30-day month at that average (`@AC-cost-4`).

An empty period is a successful answer, as with `report`. The period's syntax is
`report`'s (`7d`, `2w`, `3m`), and so is the retention notice when the window reaches
past it.

### Interfaces

Both additions are **non-abstract**, so a third-party store keeps working (ADR-0018):
- `ArticleStore.record_usage(command, usage)` and `ArticleStore.usage_between(start, end)`;
- by default, `record_usage` does nothing, and `cost` reports that the store keeps no
  usage.

## Consequences

### Positive

- The cost of a run, and of a month, is visible from the tool itself.
- No price is ever invented. A wrong price is the reader's to fix, and fixing it
  corrects history.
- The same ledger takes a paid source's units in its milestone.

### Negative

- **Prices must be set by someone.** Until they are, runs report tokens and "no price",
  as today. The setup guide tells the reader's agent to look up current prices.
- **`kb ask` is no longer write-free**, which narrows a statement in ADR-0024 and its
  spec.
- **MCP `ask` calls are not in the ledger**, so the totals understate a reader who asks
  mostly through an agent.
- **A store schema change**, migrated in place.

### Neutral

- A spending cap is a source's concern (the X milestone). This ADR only measures.

## Compliance

- [ ] api-contracts:
  - §1: `cost`;
  - §2: `prices`;
  - §3.5: `record_usage` and `usage_between`.
- [ ] data-model: the usage ledger.
- [ ] technical-spec:
  - §6: cost is now reported (NFR-008's measurement);
  - the knowledge-base section narrows "asking writes nothing".
- [ ] Enforcement mechanism:
  - a test for each `@AC-cost-` scenario, with a fake adapter reporting fixed usage;
  - a test that an unpriced model is never costed at zero;
  - the existing `kb serve` write test, unchanged.
- [ ] `docs/adr/README.md` registry row added

## References

- `docs/product/brief-social-sources.md`: property 3 and outcome 4
- Acceptance scenarios: `docs/spec/behavior/run-cost.feature`
- [ADR-0020](0020-llm-usage-reporting.md): usage reporting, which this extends
- [ADR-0024](0024-asking-the-knowledge-base.md): the read-only MCP server
- ADR-0025, proposed alongside: collecting, which this measures

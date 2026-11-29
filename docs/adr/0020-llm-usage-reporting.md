---
status: 'accepted'
date: 2026-11-29
decision-makers: [akei9]
---

# ADR-0020: LLM Adapters Report Token Usage; the Run Logs It

## Status history

- 2026-11-29 - proposed by @akei9
- 2026-11-29 - accepted by @akei9 (#259)

## Context

PRD NFR-008 and technical-spec §6 leave the acceptable runtime and per-run LLM cost open:
"never specified". On 2026-11-29 the owner chose to **measure first**. The run should report
what it used, and the target is set from real runs. Today nothing records tokens, so the cost
of a run cannot be known from the tool at all.

Each provider's SDK returns token counts with every response:

| Provider | Field |
| --- | --- |
| Anthropic | `usage.input_tokens`, `usage.output_tokens` |
| OpenAI, LiteLLM | `usage.prompt_tokens`, `usage.completion_tokens` |
| Gemini | `usage_metadata.prompt_token_count`, `usage_metadata.candidates_token_count` |

The scenarios in `docs/spec/behavior/llm-usage.feature` (`@AC-usage-1` … `@AC-usage-4`) were
written first.

## Decision Drivers

- The numbers come from the provider, not from an estimate.
- A third-party adapter keeps working unchanged (ADR-0018: a minor addition, not a break).
- No pricing table to maintain. Prices change without notice and vary by contract.

## Considered Options

1. *Each adapter logs a line per call.* No interface change, but the reader must add the
   calls up, and the scoring and summarising models are mixed in one stream. *Rejected.*
2. *A module-level tally the built-ins write and the pipeline reads.* Hidden global state,
   and invisible to third-party adapters. *Rejected.*
3. *A non-abstract `usage()` method on `LLMAdapter`, read by the pipeline.* *Chosen.*

## Decision

**Interface.** `LLMAdapter` gains two concrete, non-abstract members:

- `usage() -> LLMUsage | None`: the calls and tokens this adapter instance has recorded, per
  model. It returns `None` when nothing was recorded, which is the default for an adapter
  that never records.
- `_record_usage(model, input_tokens, output_tokens)`: for subclasses. A token count the
  response did not carry is passed as `None` and counted as missing, never as zero.

`LLMUsage` maps each model name to its calls, input tokens and output tokens. Third-party
adapters inherit both members and need no change. A third-party adapter that wants its usage
reported calls `_record_usage`.

**Built-in adapters** record once per successful response, after `_call_with_retry`. A
failed attempt that returned no response is not counted.

**Reporting.** Once the run's model work is over, the pipeline logs one INFO line per model.
That happens after summarising, or, in a dry run or when filtering leaves nothing, after
filtering:

```
LLM usage: claude-haiku-4-5-20251001 — 12 call(s), 41,230 input / 3,904 output tokens
```

When the adapter recorded nothing, it logs `LLM usage: not reported by this provider`.
Every exit after the adapters are built logs `Run finished in 83 s`.

**No money.** Nothing converts tokens to a currency.

**The target.** §6 and NFR-008 record that runtime and usage are now measured and that the
target is pending data. Setting it is the owner's decision, once real runs exist.

## Consequences

### Positive

- A self-hoster sees what each run used, per model, from the log they already keep.
- NFR-008 becomes decidable.

### Negative

- `LLMAdapter`'s public surface grows by one method, so the contract and its accuracy test
  must list it.
- Tokens are not money. The reader applies their provider's price.

### Neutral

- Usage is per adapter instance, which is one run. Nothing is stored.

## Compliance

- [ ] `api-contracts.md` §3.2 documents `usage()`, `_record_usage()` and `LLMUsage`
- [ ] `technical-spec.md` §6 and PRD NFR-008 say what is measured and that the target is
      pending
- [ ] Enforcement mechanism: tests that each built-in adapter records its SDK's counts; that a
      missing count stays missing; that the pipeline logs usage on the delivered, dry-run and
      nothing-survived paths and the elapsed time on every exit; and that an adapter which
      records nothing still runs
- [x] `docs/adr/README.md` registry row added

## References

- Acceptance scenarios: `docs/spec/behavior/llm-usage.feature`
- PRD NFR-008; technical-spec §6; #258
- [ADR-0018](0018-semver-public-surfaces.md): why an additive method is not breaking
- [ADR-0010](0010-plugin-registry.md): the adapter interfaces

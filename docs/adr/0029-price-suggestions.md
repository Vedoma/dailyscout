---
status: 'accepted'
date: 2026-12-09
decision-makers: [akei9]
---

# ADR-0029: Suggested Prices — `dailyscout prices suggest` Reads a Community List on Request

## Status history

- 2026-12-09 - proposed by @akei9
- 2026-12-09 - accepted by @akei9 (#415)

## Context

ADR-0026 has the reader set a price for every model, and Daily Scout multiplies. It
names the cost of that choice itself: someone must look the prices up. Today the setup
guide tells the reader's agent to visit each provider's pricing page.

That looking-up cannot be automated at the source:

- **No provider publishes its per-token prices through an API.** Anthropic's Models API
  returns a model's name, context size and capabilities, but no price. OpenAI and Google
  AI Studio publish none, and X only on its pricing page.
- **Anthropic's Cost API returns actual spend,** but it needs an organisation admin key,
  which is far more power than a news digest should hold.

Community lists do collect current prices. The most used is LiteLLM's
`model_prices_and_context_window.json`, a public file on GitHub that covers
Anthropic, OpenAI, Gemini and most providers LiteLLM routes to, with each entry naming
its provider. It is kept up to date by
hand, so it is usually right and sometimes days late. It knows no negotiated or regional
price.

ADR-0026 rejected prices fetched at run time and a bundled price table. That rejection
stands. This ADR adds only a way to fill `prices` faster. The scenarios in
`docs/spec/behavior/price-suggestions.feature` (`@AC-prices-1` … `@AC-prices-5`) were
written first.

## Decision Drivers

- A price Daily Scout uses is still one the reader chose (ADR-0026).
- Runs make no request beyond their sources, model and delivery.
- Any price Daily Scout shows names where it came from and when.
- No new dependency.

## Considered Options

1. **Keep looking prices up by hand.** Rejected: it is the one setup step that sends the
   reader, or their agent, to four pricing pages, and a stale price fails silently.
2. **Fill missing prices from the list during a run.** Rejected for the reasons ADR-0026
   gave: a network dependency on a third party in every run, and a price nobody chose.
3. **Read the copy of the list bundled with the `litellm` extra.** Rejected: it exists
   only when that extra is installed, and it is as old as the installed version.
4. **A command the reader runs that reads the list and prints a block to paste**
   (chosen).

## Decision

### The command

```
dailyscout prices suggest [--config PATH]
```

It reads LiteLLM's price list from its published location on GitHub and prints, as
plain text:

- a `prices` block for the configured models the list knows, ready to paste;
- the list's address and the time it was read;
- each configured model the list does not know, named as having no suggestion
  (`@AC-prices-2`);
- for a model that already has a price, the configured price beside the suggested one
  when they differ (`@AC-prices-3`).

For example:

```
Suggested prices from LiteLLM's community price list
(https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json,
read 2026-12-09 10:14 UTC). Check them against your provider's pricing page.

"prices": {
  "currency": "USD",
  "models": {
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50},
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00}
  }
}

! claude-haiku-5-5: the list prices prompts above 100K tokens higher; this is the base rate.
! gpt-x: not in the list, no suggestion.
! claude-sonnet-5-5: you set input 3.00, output 15.00; the list says 2.00, 10.00.
```

- **The models** are those `dailyscout check` warns about: `model`, `model_filter` and
  `model_summarize` (`configured_models`).
- **A model matches only its provider's entry.** The list prices the same model
  separately for each host: Bedrock regions, Vertex AI and resellers each have their own
  entries and sometimes their own prices. So the entry must be the one the list assigns
  to the configured `llm_provider`, under the model's own name or `<provider>/<model>`:
  `claude` is the list's `anthropic`, and `openai` and `gemini` keep their names. With
  `litellm`, the model name is already the list's, so only that exact entry counts.
  Anything else gets no suggestion.
- **Prices** are the list's per-token input and output prices, times one million. They
  are in US dollars. When the configured `currency` is not `USD`, the command says
  nothing was converted.
- **Only the base rate is suggested.** Long-context tiers, cached input and batch
  discounts are not part of `prices` (ADR-0026), so they are left out, and a model with
  a long-context tier is marked as having one.
- **Paid sources are not covered.** The list has no X prices, so `prices.sources` is left
  to the reader.

### What it never does

- **It never writes the configuration** (`@AC-prices-1`). The reader, or their agent,
  pastes what they agree with.
- **No other command reads the list** (`@AC-prices-5`). `run`, `kb build`, `kb ask` and
  `cost` stay as ADR-0026 left them.
- **It does not cache the list.** Each call reads it afresh, so a suggestion is never
  older than the command that printed it.

### The list is untrusted input

The list is a third party's file, so it is handled as ADR-0019 handles source content:

- it is parsed as JSON and nothing else;
- a price is used only if it is a finite, non-negative number;
- a model name from the list is printed only when it matches a configured one.

The request has a timeout. A failure to read or parse the list ends the command with a
non-zero exit and the reason, and suggests nothing (`@AC-prices-4`).

### Interfaces

- **CLI:** a `prices` group with one command, `suggest`. The group leaves room for more
  price commands without another top-level name.
- **No library interface changes.** The list's address is a constant in the module, not
  configuration. Moving it is a release.
- **The HTTP call uses `requests`,** already a dependency.

## Consequences

### Positive

- Setting prices becomes one command and a paste, and the setup guide can point the
  reader's agent at it.
- Running it again shows when a provider has changed a price the reader set.
- ADR-0026's guarantees hold: runs never fetch, and no price is used without the reader
  putting it in the configuration.

### Negative

- **A third party's figures.** A late or wrong entry in the list becomes a late or wrong
  suggestion. The output names the source and asks the reader to check, but a reader
  who pastes without checking is trusting LiteLLM's maintainers.
- **The address can move.** If LiteLLM moves or renames the file, the command fails until
  a release changes the constant.
- **Model names may not line up.** A configured name the list spells differently gets no
  suggestion, and the reader is back to the pricing page for that model.
- **Only list prices.** A reader paying through Bedrock or Vertex AI via `litellm` gets
  that host's entry, but no one gets a contract or committed-use price.

### Neutral

- The command needs network access to GitHub. Readers behind a proxy that blocks it keep
  setting prices by hand, as today.

## Compliance

- [ ] api-contracts §1: `prices suggest`.
- [ ] technical-spec: the cost section names the command and states that runs still
  fetch no prices.
- [ ] Enforcement mechanism:
  - a test for each `@AC-prices-` scenario, against a recorded copy of the list with the
    HTTP call faked;
  - a test that a malformed or negative price in the list is never suggested;
  - a test that a run makes no request to the list's address.
- [ ] Documentation: the configuration reference's Cost section and the agent setup guide
  point at the command.
- [ ] `docs/adr/README.md` registry row added

## References

- Acceptance scenarios: `docs/spec/behavior/price-suggestions.feature`
- [ADR-0026](0026-run-cost.md): the reader's prices, which this refines and does not
  replace
- [ADR-0019](0019-untrusted-source-content.md): third-party content is data
- [ADR-0018](0018-semver-public-surfaces.md): the CLI is a public surface
- LiteLLM's price list:
  <https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json>

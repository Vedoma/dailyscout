# Product Brief: Daily Scout

**Version:** 0.1 | **Date:** 2026-09-08 | **Author:** Vedoma
**Status:** Draft

> **Scope note (constitution C11).** This brief covers the Apache 2.0 core in this
> repository: a self-hostable tool a person or team runs themselves. Commercial products
> built on these extension points are out of scope here and are framed in their own
> repository.
>
> **Brownfield note.** Daily Scout shipped v0.4.0 before SDD was adopted, so this brief is
> written *after* the first working product. It frames where the project is going; what it
> does today is recorded in [`docs/spec/technical-spec.md`](../spec/technical-spec.md).

## Problem Statement

People who need to track a sector — an industry, a technology area, a competitive landscape —
have more sources than time. The usual responses each fail in a different way:

- **Reading everything** does not scale past a handful of sources.
- **Newsletters** are edited for a general audience, so relevance is coincidental.
- **AI digest tools** summarise what was published, which answers *"what happened?"* but not
  *"does this matter to me?"* — the question that actually justifies the time.

Daily Scout v0.4.0 sits in that third category today, and inherits its ceiling. Two
structural limits define the problem this project now takes on:

1. **No memory.** Each run starts from nothing. The same article can be delivered twice, no
   report can span a period, and nothing accumulates. A tool that forgets everything between
   runs cannot answer any question about a trend.
2. **No notion of the reader's situation.** Articles are scored for general interest, not
   against what the reader is actually working on, so the reader still performs the
   relevance judgement the tool was supposed to save them.

The result is a digest that is pleasant but replaceable: it condenses information without
interpreting it, and a generic assistant can now do that on demand.

## Target User

**Primary persona — the sector watcher.**
Someone accountable for knowing what is happening in a defined area: a founder tracking a
market, a consultant tracking a client's industry, an engineer tracking a technology.
They already read to keep current, already have opinions about which sources matter, and are
comfortable running a CLI tool and editing a JSON config. They self-host by preference —
their sources, and their reading, stay on their own infrastructure.

**Secondary persona — the small team.**
A handful of people sharing one sector interest, receiving output in a channel they already
use. They want a shared, accumulating picture rather than a personal feed. They do **not**
have an analyst whose job this is — which is what rules out the enterprise tools that assume
one.

This persona is **real but deliberately bounded**: the team is served by *shared delivery* —
one configuration, one context, one digest reaching everyone — and nothing more. The core
holds no per-user state, no accounts and no per-member preferences. That boundary is what
the already-shipped chat adapters actually support, and drawing it here keeps the core from
drifting into multi-user territory that belongs elsewhere (C11).

**User context.** Both run the tool themselves — locally, in a container, or on a schedule —
and supply their own LLM credentials. Both are willing to describe their situation once in
order to get output tuned to it.

## Value Proposition

> For **someone accountable for a sector** who **has more sources than reading time**,
> Daily Scout is **a self-hosted intelligence tool** that **monitors chosen sources,
> remembers what it has read, and reports what developments mean for their situation**.
> Unlike **summarisation tools that condense the last 24 hours and forget them**, it
> **accumulates a durable picture over time and interprets it against a stated context**.

Three properties carry that claim, and each is a deliberate commitment rather than a feature:

- **It remembers.** Persistence is the difference between a digest and an intelligence tool.
  It is what makes "what changed this month" answerable at all.
- **It knows who it is reporting to.** A stated context turns generic relevance into specific
  relevance — the judgement the reader currently makes by hand.
- **It shows its sources.** Every assertion links what it came from (constitution C12). In a
  category where a 2025 BBC/EBU study found significant errors in a large share of
  AI-generated news answers, verifiability is the product, not a nicety.

The unit of output is a **report the reader chooses to read**, not an interruption. Alerting
on individually significant events is a plausible later capability, but it is deliberately
deferred: it needs a defensible definition of "significant" and enough retained history to
calibrate one, neither of which exists before memory does.

## Success Outcomes

| # | Outcome | Measurable Signal |
| --- | --- | --- |
| 1 | The tool stops repeating itself | An article delivered once is not delivered again in a later run over an overlapping window |
| 2 | A period can be reported on, not just a day | A report covering an arbitrary past window (within a 90-day default retention) can be produced without re-fetching |
| 3 | Output is specific to the reader | With a stated reader profile, scoring puts more of that reader's relevant articles in the top five than without one — measured by ADR-0021's labelled evaluation |
| 4 | Claims are checkable | Every delivered assertion links its source; verified by tests over rendered output |
| 5 | It is genuinely self-hostable | A new user goes from install to a first useful digest without editing source code |
| 6 | It can be extended without forking | A third party adds a source, LLM, or delivery adapter in a separate package (ADR-0010) |

Outcomes 1, 2, 4, 5 and 6 are objectively testable. Outcome 3 is measured by an opt-in
evaluation against a real model (ADR-0021, PRD Objective 3), so it is a success criterion
once that evaluation meets its target. No dates are set: the plan is a sequence, not a
schedule.

## Explicit Out-of-Scope

- **Being a general assistant.** Daily Scout watches sources and reports on them. Email,
  calendars, and task management are not in scope for this repository.
- **A hosted service, multi-tenancy, accounts, or billing.** The core is single-tenant and
  runs where its user runs it (C11). Teams share one configuration; there is no per-user
  state.
- **Interruptive alerting**, for now. The output is a report, not a notification stream —
  see the value proposition above for why this is sequenced rather than rejected.
- **A web interface.** The surfaces are the CLI and the delivery adapters.
- **Being a search engine over the whole web.** Sources are chosen by the user, deliberately.
- **Replacing the reader's judgement.** The tool ranks, summarises and links; the human
  decides. This is why sources are always shown.
- **Publishing anything.** Output goes to destinations its user configures. Nothing is public.

## Open Questions

| # | Question | Owner | Due Date |
| --- | --- | --- | --- |
| — | None open. | — | — |

### Resolved

| Question | Decision | Date |
| --- | --- | --- |
| Report or alerts? | Report first; alerting deferred until memory can calibrate significance | 2026-09-08 |
| When does alerting come? | Now, for what affects a stake the reader declares; [`brief-impact.md`](./brief-impact.md) | 2026-12-25 |
| How long is history retained? | 90 days by default, user-configurable | 2026-09-08 |
| Is the team persona real for the OSS core? | Yes, bounded to shared delivery — no per-user state | 2026-09-08 |
| More source types now? | No — ship the ADR-0010 registry first and let demand choose the next adapter | 2026-09-08 |
| How is "relevance improved" measured for outcome 3? | An opt-in, labelled evaluation: profile against no profile, precision@5 (ADR-0021) | 2026-11-29 |

# Product Brief — Direction After M12: What It Means for You

**Version:** 0.1 | **Date:** 2026-12-25 | **Author:** Vedoma
**Status:** Accepted direction (2026-12-25)
**Parent:** [`brief.md`](./brief.md), whose deferred alerting this takes up, and
[`brief-research-assistant.md`](./brief-research-assistant.md)

> **Scope (constitution C11).** This covers the Apache 2.0 core only: one configuration, one
> reader or one shared team context, self-hosted.
>
> **Status.** The owner set this direction on 2026-12-25. It frames the problem; ADR-0034,
> ADR-0035 and ADR-0036 decide the design and wait for the owner's acceptance, and
> milestone M13 plans the work.

## Problem Statement

The owner's words, 2026-12-25: Daily Scout should provide "all information from various
areas of my interests - both on request, and proactively informing me when certain things
impact or may impact my projects, work, or life". And: why would someone choose it over a
general assistant?

Being proactive is no longer an answer. General assistants now send morning briefs, watch
connected accounts and speak up between them. They are better than Daily Scout at
conversation, at taking actions, and at email and calendars, and will stay so.

What the owner asks for is a different job: watching a *field*, from sources the reader
chose, for what changes the reader's plans. Daily Scout does half of it. Four things are
missing:

- **It does not know what is at stake.** A profile says who is reading and what interests
  them. It cannot say "we launch this in Germany in spring, and it depends on that rule".
  So an article is relevant or not; it never *affects* something.
- **It cannot interrupt.** Whatever happens waits for the digest and is ranked there among
  everything else.
- **Its silence means nothing.** A day with no relevant article sends nothing and ends as a
  failed run. A feed that stopped answering is a line in a log. The reader cannot tell "all
  quiet" from "not looking".
- **Nobody has measured it.** ADR-0021 gave relevance a method; no result against a real
  model is on record. A claim to know what matters to a reader has to be shown.

## Target User

The sector watcher of the parent briefs, now described by **what they have at stake**:
someone with a handful of projects, duties or personal plans that outside events can change,
who follows several fields because of them, and who is accountable for not being surprised.

## Value Proposition

> For **someone whose plans depend on what happens in the fields they follow**, Daily Scout
> **watches the sources they chose, says which of their projects a development affects and
> on what evidence, and shows what it checked when it stays silent**. Unlike a general
> assistant, it can be held to account: for its sources, for its judgement and for its
> silence.

What carries the claim:

- **Declared, not inferred.** The reader writes down what is at stake. Daily Scout never
  reads a mailbox or a calendar to guess it.
- **Evidence for every judgement.** An impact quotes the sentence it rests on, and code
  checks that the sentence is in the article (C12).
- **Accountable silence.** Every quiet day is a statement of what was checked, what failed
  and what came close.
- **Already true, and kept:** the reader's own sources, model and machine, and a memory in
  plain files.

## Success Outcomes

1. **Stakes:** a reader describes up to ten projects, duties or plans once, and every
   article is considered against them.
2. **Impact with evidence:** each impact names the stake, says how it is affected, and
   carries a verified quote and a link. One whose quote cannot be verified never interrupts.
3. **Rare, single alerts:** only a direct impact interrupts, once per event however many
   articles report it, within a daily limit the reader sets.
4. **Accountable silence:** a quiet period says how many articles were read, from how many
   sources, which sources failed, and how many articles came close. Daily Scout never
   reports quiet when it could not look.
5. **On request:** "what has affected this project since March" is answered from the store,
   without a model.
6. **Proven, not claimed:**
   - a labelled evaluation reports missed impacts and false alarms, per model;
   - a three-week trial on real stakes compares Daily Scout with two general assistants
     given the same stakes, counting misses, false alarms, repeats and unsupported claims.

   Until the trial shows fewer misses, and no more false alarms, than either assistant,
   the documentation does not claim that Daily Scout is better at this.

## Explicit Out-of-Scope

- **Acting for the reader.** Daily Scout informs; it does not send, buy or book.
- **Email, calendars, chats and files as sources of what is at stake.** The reader
  declares it.
- **Being an always-on service.** Daily Scout runs when the reader's scheduler starts it.
  An alert is as prompt as those runs are frequent.
- **A chat interface**, as in the parent briefs. An agent can ask over MCP.
- **Advice.** An impact says what is affected and why. It is never legal, medical or
  financial advice.
- **Learning from ratings of alerts.** Worth considering once the trial shows where the
  judgement goes wrong.

## What this changes in earlier documents

The first brief and PRD US-012 deferred alerting until two things existed: retained history,
which there has been since M1, and a defensible definition of "significant". A declared
stake gives that definition: an event is significant when it changes something the reader
said is at stake. The deferral ends here. The PRD is amended with the plan for M13.

## What comes next

- [`impact.feature`](../spec/behavior/impact.feature),
  [`alerts.feature`](../spec/behavior/alerts.feature) and
  [`coverage.feature`](../spec/behavior/coverage.feature): the scenarios, written first.
- ADR-0034 (stakes and impact), ADR-0035 (alerts and how often to look) and ADR-0036
  (coverage, and impact on request), for the owner's acceptance.
- Then milestone M13 in `docs/plan/milestones.md`.

# Product Brief — Direction After M4: The Knowledge Base

**Version:** 0.1 | **Date:** 2026-11-30 | **Author:** Vedoma
**Status:** Draft — for review, not yet accepted
**Parent:** [`brief.md`](./brief.md), whose value proposition this continues

> **Scope (constitution C11).** This covers the Apache 2.0 core only: one configuration, one
> reader or one shared team context, self-hosted. Anything that needs accounts, per-member
> state or hosting is outside this repository.
>
> **Status of this draft.** It frames a problem and a direction, not a design. Facts about
> what ships today are stated plainly. Inferences are marked `[INFERRED - CONFIRM]` and gaps
> `[OPEN - REQUIRES INPUT]`. Nothing here is planned until it is accepted and decomposed into
> milestones.

## Problem Statement

M1–M4 delivered the first half of the brief's promise: Daily Scout **remembers**. Each run
records what it delivered, with the model's summary and its reason for selecting the article.
`dailyscout report` reads that history back for any window within retention.

What it cannot do is **connect** what it remembers. The store is a list of articles in
delivery order, and so is the report: each article is an island. The questions a sector
watcher actually asks cut across articles:

- *What do we know about this company, and what has changed since last month?*
- *Which themes keep recurring, and which are new?*
- *Has anything contradicted what we read two months ago?*

Answering them still means the reader re-reading the history and making the connections by
hand. That is the same judgement the tool exists to save. A report shows what was read, but
not what it adds up to.

Three facts about today's data shape the problem:

- **Only delivered articles are stored.** That is about `top_n_stories` per run (10 by
  default), not everything fetched.
- **History is pruned** after `retention_days` (90 by default), so the picture cannot
  outlive the retention bound.
- **Stored text is the summary and the reason.** The article's full text is never stored
  (ADR-0017).

## Target User

The same two personas as the parent brief, unchanged.

- **The sector watcher**, running the tool on a schedule for weeks or months, who wants the
  accumulated reading to be worth more than the sum of the digests.
- **The small team**, sharing one configuration and one context, who want a shared picture
  they can all open, without anyone maintaining it by hand. It stays bounded as before: one
  knowledge base per configuration, no per-member views.

`[INFERRED - CONFIRM]` Both are comfortable reading plain Markdown files and keeping them in a
folder, a Git repository or a notes app, because they already edit JSON configuration and
read Markdown reports.

## Value Proposition

> For **someone who has run Daily Scout long enough to have a history**, the knowledge base
> turns **what was read** into **what is known**: a durable, linked, human-readable picture of
> the sector, organised by the companies, technologies and themes that recur, with every
> statement linked to the articles it came from. Unlike a chronological report or a chat
> answer that is forgotten afterwards, it **accumulates**, and the reader owns it as plain
> files.

Four properties would carry that claim. Each is offered for review, not settled:

- **It is the reader's, in an open format.** Plain files that open in any editor, can be
  versioned, and outlive the tool. No database is needed to read them, and there is no
  lock-in (C9).
- **Every statement carries its source.** C12 applies to the knowledge base as it does to the
  digest. A claim without a link to a stored article is a defect.
- **It changes visibly.** A run that updates the picture shows what changed and why. Nothing
  rewrites the reader's knowledge silently. `[OPEN - REQUIRES INPUT]` Is that a log of
  changes, or proposals the reader approves?
- **It can be asked.** A question about the sector is answered from the knowledge base and
  the store, citing them, rather than from the model's general knowledge.

## Success Outcomes

| # | Outcome | Measurable Signal |
| --- | --- | --- |
| 1 | History becomes connected | After a month of daily runs, every organisation or theme mentioned in at least N delivered articles has one place collecting them `[OPEN - REQUIRES INPUT: N]` |
| 2 | Claims stay checkable | 100% of statements in the knowledge base link a stored article; checked by tests over generated output |
| 3 | The reader owns it | The knowledge base is plain files, readable without Daily Scout installed |
| 4 | Change is visible | Every update to an existing page can be attributed to the run and the articles that caused it |
| 5 | Questions get grounded answers | A question about a tracked organisation is answered with citations to stored articles only, and says so when the history holds nothing relevant |
| 6 | Cost stays bounded | Building and updating the knowledge base reports its model usage like a run does (ADR-0020), and its cost per run is bounded by configuration |

`[OPEN - REQUIRES INPUT]` No targets or dates are set. Outcomes 2–4 are testable. Outcomes 1
and 5 depend on the quality of model output and would need an evaluation like ADR-0021's
before they can be claimed.

## Explicit Out-of-Scope

- **Multiple users, accounts, permissions or per-member views.** One configuration has one
  knowledge base (C11).
- **A web interface or a hosted knowledge base.** The surfaces stay the CLI, the files and
  the delivery adapters.
- **Ingesting the reader's own documents, email, chat or internal wikis.** The knowledge
  base is built from the sources Daily Scout watches.
- **General web search or the model's own knowledge as a source.** What the knowledge base
  says comes from stored articles, or it is not said.
- **Alerting.** It is still deferred, as in the parent brief. A connected history is what
  could eventually calibrate "significant", but that is a later decision.
- **Replacing the reader's judgement.** The knowledge base organises and links; the reader
  decides what it means.

## Open Questions

| # | Question | Owner | Due Date |
| --- | --- | --- | --- |
| 1 | **The unit of knowledge.** Pages per organisation, per theme, a timeline, or a combination? Who decides which entities get a page: the model, a threshold, or the reader's `watch` list? | Vedoma | [OPEN] |
| 2 | **Derived or edited?** Is the knowledge base regenerated from the store, so it is disposable and reproducible, or does the reader edit it too? If so, how do their edits survive the next update? | Vedoma | [OPEN] |
| 3 | **Update policy.** Does an update apply directly with a visible change log, or does it propose changes for the reader to approve? | Vedoma | [OPEN] |
| 4 | **Retention.** History is pruned after 90 days. Does the knowledge base keep what it learned from pruned articles, and if so, how does a statement keep its source once the article record is gone? | Vedoma | [OPEN] |
| 5 | **What it is built from.** Only delivered articles, and only their summaries and reasons? Or should more be stored: articles that scored but were not delivered, or the article text ADR-0017 deliberately does not keep? | Vedoma | [OPEN] |
| 6 | **Asking.** A CLI command, an MCP server so other agents and editors can query it, or both? | Vedoma | [OPEN] |
| 7 | **Untrusted content that persists.** ADR-0019 bounds hostile text within one run. In a knowledge base it would persist and accumulate. Is ADR-0019 enough, or does persistent content need its own decision? | Vedoma | [OPEN] |
| 8 | **Cost.** Building pages means model calls over history. Is there a per-run budget, and does a first build over 90 days of history need a separate bound? | Vedoma | [OPEN] |

## What would come next

If this direction is accepted:

1. Resolve questions 1–5. They decide the on-disk format, a public contract under ADR-0018,
   so they need an ADR before any code.
2. Write the acceptance scenarios (C10).
3. Fold the outcomes into the PRD and plan the work as milestone M5 and onwards.

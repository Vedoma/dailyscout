# Product Brief — Direction After M4: The Knowledge Base

**Version:** 0.3 | **Date:** 2026-12-01 | **Author:** Vedoma
**Status:** Accepted direction (2026-11-30); all questions resolved
**Parent:** [`brief.md`](./brief.md), whose value proposition this continues

> **Scope (constitution C11).** This covers the Apache 2.0 core only: one configuration, one
> reader or one shared team context, self-hosted. Anything that needs accounts, per-member
> state or hosting is outside this repository.
>
> **Status.** The owner accepted this direction on 2026-11-30 together with the answers
> to questions 1–5 below. It frames a problem and a direction; the design is decided in an
> ADR, and the work is planned as milestones. Inferences are marked `[INFERRED - CONFIRM]`.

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
  rewrites the reader's knowledge silently: each update records what it changed, and from
  which articles.
- **It can be asked.** A question about the sector is answered from the knowledge base and
  the store, citing them, rather than from the model's general knowledge.

## Success Outcomes

| # | Outcome | Measurable Signal |
| --- | --- | --- |
| 1 | History becomes connected | After a month of daily runs, every organisation mentioned in at least N delivered articles, and every organisation the reader watches, has one page collecting them (N decided in the design ADR) |
| 2 | Claims stay checkable | 100% of statements in the knowledge base link a stored article; checked by tests over generated output |
| 3 | The reader owns it | The knowledge base is plain files, readable without Daily Scout installed |
| 4 | Change is visible | Every update to an existing page can be attributed to the run and the articles that caused it |
| 5 | Questions get grounded answers | A question about a tracked organisation is answered with citations to stored articles only, and says so when the history holds nothing relevant |
| 6 | Cost stays bounded | Building and updating the knowledge base reports its model usage like a run does (ADR-0020), and its cost per run is bounded by configuration |

No dates are set. Outcomes 2–4 and 6 are testable. Outcomes 1 and 5 depend on the quality
of model output and would need an evaluation like ADR-0021's before they can be claimed.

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
| — | None open. | — | — |

### Resolved

| Question | Decision | Date |
| --- | --- | --- |
| 1. The unit of knowledge | Pages for organisations and themes, plus a timeline. An organisation gets a page once it appears in several delivered articles; anything on the reader's `watch` list always gets one | 2026-11-30 |
| 2. Derived or edited? | Derived: regenerated from what Daily Scout stores, so reproducible and disposable. The reader's own notes live in an area the tool never writes to, so nothing has to be merged | 2026-11-30 |
| 3. Update policy | Updates apply directly; each one is recorded in a change log naming the pages changed and the articles that changed them | 2026-11-30 |
| 4. Retention | Citations outlive the 90-day pruning: the minimal record of each cited article (title, link, source, date) is kept as long as the knowledge base cites it | 2026-11-30 |
| 5. What it is built from | Delivered articles' summaries and reasons — what is stored today. Whether to store more is revisited once the first knowledge base exists | 2026-11-30 |
| 6. Asking | Both: a CLI command, and an MCP server so other agents and editors can query it. How each works is decided in the asking milestone's ADR | 2026-12-01 |
| 7. Untrusted content that persists | ADR-0019's boundaries apply to stored and extracted text; a steered statement persists, which is why every statement is cited (ADR-0023) | 2026-11-29 |
| 8. Cost | One scoring-sized call per `batch_size` new articles, at most `kb_max_articles_per_build` per build (ADR-0023) | 2026-11-29 |

## What comes next

If this direction is accepted:

1. Write the acceptance scenarios (C10).
2. Decide the on-disk format and the build operation in an ADR, answering questions 7 and 8 —
   the format is a public contract under ADR-0018.
3. Plan the work as milestone M5 (building the knowledge base) and a later milestone for
   asking it (question 6).

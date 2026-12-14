# CHANGE-0016: Research papers as a source

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-12-12

## Why

The owner wants Daily Scout to read the new papers of the fields the reader follows. A
survey of open catalogs by discipline (#497–#501) found that most fields have one that
publishes a feed or is carried by Crossref. ADR-0030 designs a `papers` source: the reader
picks disciplines from a catalog Daily Scout ships; arXiv and HAL are read as feeds and
thirteen preprint servers through Crossref; reading is bounded per run and shared between
catalogs; papers are mixed into the digest. The scenarios in
`docs/spec/behavior/research-papers.feature` (`@AC-paper-1` … `@AC-paper-11`) were written
first.

## Scope

**In scope**

- The shipped catalog `src/dailyscout/feeds/papers.json`, each feed and query checked
  against the live catalog.
- `papers` (`disciplines`, `max_per_run`, `contact_email`), validated.
- The `papers` source: feeds and Crossref, revised papers skipped, the window measured from
  the listing, the bound shared by turns, the rate limits and the contact address.
- Documentation and CHANGELOG.

**Explicitly not in scope**

- **An adapter per catalog** (arXiv API, PubMed, Europe PMC, OSF): #497–#501 stay open
  for it.
- **Catalogs whose terms reserve automated or AI use,** or that need a key, scraping or
  a paid plan.
- **Any change to scoring or delivery.**
- **Remembering what a catalog listed**: sources stay stateless.

## Affected spec sections

- `docs/spec/technical-spec.md` §2.2, §2.3, §5, §8
- `docs/spec/api-contracts.md` §2, §3.4
- `docs/plan/backlog.md` — TASK-091 … TASK-095

## Rollout / risk

**Additive.** Nothing changes unless `papers` is listed in `source`.

**The risk worth naming** is scoring cost: a busy discipline lists hundreds of papers a
day, and every article fetched is scored. `max_per_run` bounds it, and the log says what
was left out.

**Reversibility.** Removing `papers` from `source` stops all reads.

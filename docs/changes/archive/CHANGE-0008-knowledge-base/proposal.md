# CHANGE-0008: A knowledge base built from delivered history

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-11-30

## Why

Daily Scout remembers what it delivered (M1) but connects none of it: the store and the
report are lists in delivery order. The accepted brief `docs/product/brief-knowledge-base.md`
sets the direction and ADR-0023 the design: extract each delivered article once, keep the
extractions and minimal citations in the store beyond pruning, and render plain Markdown
pages deterministically. The scenarios in `docs/spec/behavior/knowledge-base.feature`
(`@AC-kb-1` … `@AC-kb-11`) were written first.

## Scope

**In scope**

- `kb_path`, `kb_min_mentions`, `kb_max_articles_per_build`, validated.
- Store schema v2 with `kb_citations`, `kb_mentions`, `kb_extracted`, `kb_builds`, and the
  matching non-abstract `ArticleStore` methods.
- `LLMAdapter.extract_mentions`, implemented by the four built-ins, with ADR-0019 framing and
  validation.
- The renderer: organisation, theme and month pages, index, change log, manifest.
- `dailyscout kb build`, with the per-build bound, the ownership guard and usage reporting.
- Documentation, CHANGELOG, and the PRD's NFR-009 exception.

**Explicitly not in scope**

- **Asking the knowledge base** (CLI or MCP) — a later milestone with its own ADR.
- **Synthesised prose, alias merging, re-extraction** after the profile changes.
- **Running the build from `dailyscout run`.** The reader schedules `kb build`.

## Affected spec sections

- `docs/spec/technical-spec.md` §2.1, §2.2, §2.4, a new knowledge-base section, §5, §6
- `docs/spec/api-contracts.md` §1, §2, §3.2, §3.5
- `docs/spec/data-model.md` (the four tables, schema version 2)
- `docs/product/prd.md` NFR-009
- `docs/plan/backlog.md` — TASK-038 … TASK-043

## Rollout / risk

**Additive.** Nothing changes for a reader who never runs `kb build`, except the store's
schema migration from version 1 to 2, which only adds tables.

**The risk worth naming** is the reader's files: the build writes into a directory the reader
also uses. That is why it keeps a manifest, refuses to overwrite a file it did not create,
and never touches `notes/`.

**Reversibility.** Deleting `kb_path` removes the pages; the extractions stay in the store
and a later build recreates the pages identically.

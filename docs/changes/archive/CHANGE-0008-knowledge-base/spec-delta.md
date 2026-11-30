# Spec delta - CHANGE-0008

The decision is ADR-0023; this records where it lands in the living spec.

## ADDED - technical-spec, a knowledge-base section

`dailyscout kb build`: extract (new delivered articles only, oldest first, at most
`kb_max_articles_per_build`, batched by `batch_size`, with `model_filter`), then render
(deterministic; no model). Page rules, slugs, change log derivation, the manifest and the
ownership stop, as in ADR-0023.

## MODIFIED - §2.1 CLI, §2.2 Configuration

**After:** the `kb build` command; `kb_path` (default `knowledge-base` beside the store),
`kb_min_mentions` (≥1, default 3), `kb_max_articles_per_build` (≥1, default 300).

## MODIFIED - §2.4 LLM adapters

**After:** `extract_mentions`, its prompt (ADR-0019 framing over title, source, summary and
reason), and its validation (names ≤80 characters, statements ≤300, themes exactly one of
the profile's interests).

## MODIFIED - data-model; api-contracts §3.5

**After:** schema version 2 adds `kb_citations`, `kb_mentions`, `kb_extracted`, `kb_builds`;
`retention_days` does not prune them. `ArticleStore` gains non-abstract knowledge-base
methods that raise `NotImplementedError` by default.

## MODIFIED - §5 Security, §6 Performance

**After:** ADR-0019's boundaries cover extraction and knowledge-base rendering; a build costs
one call per `batch_size` new articles, bounded per build.

## MODIFIED - PRD NFR-009

**After:** the knowledge-base tables are the documented exception to automatic pruning.

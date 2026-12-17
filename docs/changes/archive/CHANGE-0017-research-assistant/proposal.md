# CHANGE-0017: A research assistant

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-12-17

## Why

The owner wants Daily Scout to "collect data from various sources, supplement the knowledge
base with key information, and be able to respond and provide suggestions" to questions
about trends and regions (`docs/product/brief-research-assistant.md`, 2026-12-17). Three
decisions design it:

- ADR-0031: the knowledge base learns from every relevant article, and keeps topics,
  places and world areas.
- ADR-0032: a question is planned before the search; answers come in sections, with figures
  counted by code and suggestions that cite their evidence; `kb trends` counts what is
  rising.
- ADR-0033: checked feed collections for health AI, health regulation and veterinary
  medicine.

The scenarios in `knowledge-base-coverage.feature`, `research-answers.feature` and
`feed-collections.feature` were written first.

## Scope

**In scope**

- Schema 7 and `record_kept`; `kb_scope`; topics, places and areas; their pages.
- `plan_question` and `kb_ask_plan`; planned selection; figures; sections and suggestions;
  `kb ask --format`; `kb trends`; the MCP `ask`, `search` and `trends` tools.
- `feed_collections` and three collections; feed items dated by their update time when
  they carry no publication time.
- Documentation and CHANGELOG.

**Explicitly not in scope**

- **Embeddings, a vector index or a second provider** (brief, out of scope).
- **Re-extracting articles** already extracted.
- **A conversation:** one question, one answer.
- **Any change for a reader who sets none of the new settings,** apart from the larger
  default `kb_ask_max_articles` and the planning call that `kb ask` now makes.

## Affected spec sections

- `docs/spec/technical-spec.md` §2.2, §2.3, §2.4, §2.6, §2.8, §4.3
- `docs/spec/api-contracts.md` §1, §2, §3.2, §3.5
- `docs/plan/backlog.md`: TASK-097 … TASK-108

## Rollout / risk

**Mostly additive.** `kb_scope` and `feed_collections` change nothing until set. `kb ask`
changes for everyone: one planning call per question (switched off with `kb_ask_plan:
false`), up to 30 articles, and a longer, sectioned answer. The CHANGELOG says so.

**The risk worth naming** is cost: kept articles add extraction, and planned, longer answers
add tokens per question. Both are bounded by settings and logged in the usage ledger
(ADR-0026).

**Reversibility.** `kb_scope: "delivered"`, `kb_ask_plan: false` and removing
`feed_collections` return each part to its earlier behaviour. Schema 7 is not reversible,
as no store migration has been.

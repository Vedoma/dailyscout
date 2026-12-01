# CHANGE-0009: Asking the knowledge base

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-12-01

## Why

M5 organised the delivered history into pages, but learning anything still means reading
them. The brief `docs/product/brief-knowledge-base.md` promises grounded answers (outcome 5),
from the CLI and over MCP (its answer to question 6). ADR-0024 designs it: select the
articles in code, answer in one call whose every sentence cites an article it was given, and
serve the same over a read-only MCP server. The scenarios in
`docs/spec/behavior/knowledge-base-asking.feature` (`@AC-ask-1` … `@AC-ask-11`) were written
first.

## Scope

**In scope**

- `kb_ask_max_articles`, validated.
- `ArticleStore.kb_article_texts`, non-abstract, implemented by the SQLite store.
- Selection: BM25 over the knowledge-base records, organisations named in the question first,
  deterministic.
- `LLMAdapter.answer_question` and `KBAnswer`, implemented by the four built-ins, with
  ADR-0019 framing and validation.
- `dailyscout kb ask`.
- The optional `mcp` extra and `dailyscout kb serve` with `search`, `read_page` and `ask`.
- Documentation and CHANGELOG.

**Explicitly not in scope**

- **Embeddings** or any ranking that calls a model.
- **An HTTP transport** for the MCP server, or any network listener.
- **An evaluation of answer quality.**
- **Conversation**: each question stands alone.

## Affected spec sections

- `docs/spec/technical-spec.md` §2.1, §2.2, §2.4, the knowledge-base section, §5
- `docs/spec/api-contracts.md` §1, §2, §3.2, §3.5, and a new section for the MCP tools
- `docs/plan/backlog.md` — TASK-045 … TASK-052

## Rollout / risk

**Additive.** Nothing changes for a reader who never asks. The store's schema is unchanged.
The core install gains no dependency; the MCP server needs `dailyscout[mcp]`.

**The risk worth naming** is the MCP server, the first surface through which another program
drives Daily Scout. That is why it speaks only stdio, offers only reading tools, renders
pages in memory instead of opening files, and frames every result as third-party data.

**Reversibility.** Removing the commands and the extra removes the feature; nothing it does
is stored.

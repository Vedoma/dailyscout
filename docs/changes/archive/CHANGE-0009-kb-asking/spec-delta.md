# Spec delta - CHANGE-0009

The decision is ADR-0024; this records where it lands in the living spec.

## MODIFIED - technical-spec, the knowledge-base section

**After:** asking. Selection (one document per cited article; BM25 with `k1` 1.2 and `b`
0.75 over case-folded `\w+` tokens; organisations named in the question first; ties newest
first, then by link; at most `kb_ask_max_articles`; nothing selected means no call). The
answer call, its validation (citations from the call only, uncited sentences dropped, at
most 12 sentences of at most 400 characters; questions at most 500 characters), the plain-
text output with control characters removed, and the MCP server.

## MODIFIED - §2.1 CLI, §2.2 Configuration

**After:** `kb ask QUESTION` and `kb serve`; `kb_ask_max_articles` (≥1, default 20).

## MODIFIED - §2.4 LLM adapters; api-contracts §3.2

**After:** `answer_question(question, articles, config) -> KBAnswer`, non-abstract, with
`model_summarize`.

## MODIFIED - api-contracts §3.5

**After:** `kb_article_texts(links)`, non-abstract, returning an empty dict by default.

## ADDED - api-contracts, the MCP tools

`search(query, limit)`, `read_page(path)`, `ask(question)`: arguments and results, as a
public contract under ADR-0018.

## MODIFIED - §5 Security

**After:** the question and MCP results are untrusted; the server is stdio-only and
read-only, and `read_page` never opens a file.

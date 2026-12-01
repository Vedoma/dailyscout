---
status: 'accepted'
date: 2026-12-01
decision-makers: [akei9]
---

# ADR-0024: Asking the Knowledge Base — Retrieval in Code, One Cited Answer, a CLI Command and a Read-Only MCP Server

## Status history

- 2026-12-01 - proposed by @akei9
- 2026-12-01 - accepted by @akei9 (#299)

## Context

M5 delivered `dailyscout kb build` (ADR-0023): every delivered article is extracted once,
and its citation record, the organisations it concerns with a statement each, and the
reader's interests it matches are kept in the store beyond pruning. The pages are rendered
from those records.

The brief `docs/product/brief-knowledge-base.md` promises that the knowledge base *can be
asked* (outcome 5): a question about a tracked organisation is answered with citations to
stored articles only, and says so when the history holds nothing relevant. Its answer to
question 6, given on 2026-12-01, is **both** a CLI command and an MCP server, so that other
agents and editors can query it. The scenarios in
`docs/spec/behavior/knowledge-base-asking.feature` (`@AC-ask-1` … `@AC-ask-11`) were written
first.

Three facts constrain the design:

- **The history is too big to send whole.** At default settings the knowledge base gains
  about 3,650 articles a year. A question must be answered from a bounded selection.
- **The store has no index for meaning.** Finding articles by meaning would need embeddings:
  a new provider call per article, a new dependency, and results that change with the
  embedding model.
- **The answer is a generated claim** (C12). Each sentence must link the stored article it
  came from, and the model must be unable to cite anything it was not given.

## Decision Drivers

- Every sentence shown is grounded in an article the model was given.
- A question costs at most one model call, of bounded size, and nothing when the history has
  nothing to offer.
- How articles are found is deterministic and testable without a network.
- The MCP server cannot change anything and cannot read the reader's files.
- `pip install dailyscout` gains no dependency.
- The CLI and the MCP server give the same results for the same request.

## Considered Options

### Finding the articles

1. *Send the model the index and let it pick pages.* Two calls per question, and a question
   about a theme the reader never declared finds nothing. *Rejected.*
2. *Embeddings.* Better at paraphrase, but every article costs another call, the vectors
   need storage and a dependency, and two embedding models rank differently. *Rejected for
   now*; nothing here prevents adding it later behind the same interface.
3. *Lexical ranking in code over what the store holds.* Free, deterministic, offline.
   It misses a paraphrase that shares no word with the article. *Chosen.*

### The MCP server

1. *Hand-written JSON-RPC over stdio.* No dependency, but the protocol is versioned and
   evolving, and keeping up with it would be this project's job. *Rejected.*
2. *The official MCP Python SDK, as an optional extra, over stdio.* *Chosen.*
3. *An HTTP transport.* A network listener needs authentication, and hosting is out of the
   core's scope (C11, the brief's out-of-scope list). *Rejected.*

## Decision

### Finding the articles (retrieval)

The corpus is one document per article in `kb_citations`. Each document holds:

- the article's title and source;
- the name and statement of every organisation mention;
- the themes it matched;
- while its history is retained, its stored summary and reason.

Questions and documents are split into case-folded word tokens (Unicode `\w+`), and the
documents are ranked by BM25 (`k1` = 1.2, `b` = 0.75). An organisation whose name appears in
the question as whole words, ignoring case, puts all its articles first, newest first. The
rest follow by score. Ties are broken by delivery date, newest first, and then by link, so
the same store and question always give the same selection.

At most `kb_ask_max_articles` articles are kept (default 20). A question that shares no
token with any document selects nothing. Then no model is called, and the reader is told
the knowledge base holds nothing about it (`@AC-ask-3`).

### Answering

This is a new non-abstract method on `LLMAdapter`:

```python
def answer_question(self, question: str, articles: list[NewsArticle], config: dict[str, Any]) -> KBAnswer
```

It raises `NotImplementedError` by default; asking then reports that the provider does not
support it. The four built-in adapters implement it with one forced tool call, using
`model_summarize` (else `model`), because answering is writing, as summarising is. The usage
is recorded as ADR-0020 requires (`@AC-ask-5`).

The prompt frames the selected articles as ADR-0019's escaped, numbered `<article>` elements
and the question as an escaped `<question>` element. The model is told to answer only from
the articles, to cite them in every sentence, and to say when they do not answer the
question. The question is framed too: over MCP it comes from another program, which may
itself have read hostile text.

The tool answer is:

- `answerable`: a boolean;
- `sentences`: a list, each with `text` (at most 400 characters) and `articles`, the
  numbers of the articles it draws on.

It is validated as ADR-0019 requires:

- Citation numbers must come from this call. Any others are dropped.
- A sentence left with no citation is dropped and logged (`@AC-ask-2`).
- At most 12 sentences are kept.

If `answerable` is false, or no sentence survives, the reader is told the knowledge base
does not answer the question (`@AC-ask-4`).

A question is at most 500 characters. A longer one is refused before any work is done.

### What is shown

The CLI prints plain text. Each sentence is followed by its citation numbers, and a source
list follows, giving each cited article's title, source, delivery date and link. Control
characters other than newline are removed from everything printed, so neither an article
nor the model can move the cursor, recolour or erase the terminal (`@AC-ask-7`, C6). A
citation record outlives pruning, so a pruned article is cited like any other
(`@AC-ask-6`).

### The CLI command

```
dailyscout kb ask QUESTION [--config PATH] [--verbose]
```

| Outcome | Exit code |
| --- | --- |
| An answer is shown | 0 |
| The knowledge base holds nothing about the question | 0 |
| The articles do not answer the question | 0 |
| No knowledge base has been built: "Run `dailyscout kb build` first." (`@AC-ask-11`) | 1 |
| A configuration, store or model failure, or an unsupported provider | 1 |

### The MCP server

```
dailyscout kb serve [--config PATH]
```

It speaks MCP over stdio and runs until the client disconnects. Logs go to stderr, because
stdout carries the protocol. It offers three tools:

| Tool | Arguments | Returns | Model call |
| --- | --- | --- | --- |
| `search` | `query`, optional `limit` ≤ `kb_ask_max_articles` | The selected articles, ranked as above: number, title, link, source, delivery date, statements, themes, and the summary while retained | None |
| `read_page` | `path`, e.g. `index.md`, `organisations/acme.md` | That page's Markdown, rendered from the store as `kb build` would write it | None |
| `ask` | `question` | The validated answer: sentences with citation numbers, the cited articles, and whether it was answerable | One |

The three tools return what the CLI and the build produce for the same request (`@AC-ask-8`):

- `search` returns the same selection `ask` would send.
- `read_page` returns the same bytes `kb build` writes.

**Read-only by construction** (`@AC-ask-9`):

- Each call opens the store, reads, and closes it. No tool writes a record.
- `read_page` renders pages in memory and looks the path up among them. It never opens a
  file, so `notes/`, the manifest and anything else on disk are unreachable, whatever path is
  given. An unknown path is an error that points to `index.md`.
- Opening the store migrates an older schema in place, as every command does (ADR-0023).

Every tool description states that results contain third-party text, to be treated as data.

**An optional extra** (`@AC-ask-10`). The server uses the official MCP Python SDK, installed
with `pip install "dailyscout[mcp]"`. Only `kb serve` imports it. Without it, `kb serve` exits
1, naming that install command, before it opens anything. Every other command is unaffected.

### Interfaces and configuration

- `LLMAdapter.answer_question`, as above, and a `KBAnswer` dataclass beside
  `ArticleMentions`. Both are additive under ADR-0018.
- `ArticleStore.kb_article_texts(links) -> dict[str, tuple[str | None, str | None]]`: the
  stored summary and reason of each link still in history. It is non-abstract and returns an
  empty dict by default. A third-party store therefore still answers, from statements only.
- One new key:

  | Key | Type | Default |
  | --- | --- | --- |
  | `kb_ask_max_articles` | integer ≥ 1 | `20` |

## Consequences

### Positive

- Every sentence shown traces to an article the model was given, and so does every answer
  an MCP client receives.
- An empty or irrelevant question costs nothing. Searching and reading pages over MCP always
  cost nothing, so an agent can use its own model on the results.
- Retrieval is reproducible and testable offline.
- Installing the core is unchanged.

### Negative

- **Lexical retrieval misses paraphrase.** A question that shares no word with the article
  text does not find it. Organisation names, which carry most questions, match exactly.
- **Common words still select articles.** A question made only of common words sends the
  bound's worth of loosely related articles. It costs one call, and the model can say the
  articles do not answer it.
- **Answer quality is not measured.** The tests pin what the model is given, what it may
  cite and what is shown. Outcome 5's quality needs a labelled evaluation like ADR-0021's,
  which this milestone does not include.
- **An MCP client is another reader of third-party text.** The results are framed as data,
  but what the client's own model does with them is outside this server's control.
- **A new optional dependency**, the MCP SDK, whose releases the `mcp` extra must track.

### Neutral

- Ranking can later move to SQLite FTS5 or embeddings behind the same selection, without a
  change to the tools or the command.

## Compliance

- [ ] api-contracts:
  - §1: `kb ask` and `kb serve`;
  - §2: `kb_ask_max_articles`;
  - §3.2: `answer_question`;
  - §3.5: `kb_article_texts`;
  - a new section for the MCP tools, a public contract under ADR-0018.
- [ ] technical-spec: the knowledge-base section gains asking and the server; §5 covers the
      question and MCP results as untrusted.
- [ ] `pyproject.toml` gains the `mcp` extra. This is a dependency change, reviewed in its
      own PR.
- [ ] Enforcement mechanism: a test for each `@AC-ask-` scenario without network access,
      including:
  - deterministic selection for a fixed store;
  - no model call when nothing matches;
  - dropped uncited and out-of-call citations;
  - stripped control characters;
  - `read_page` refusing every path outside the rendered set;
  - no store or file change across every tool;
  - the missing-extra message.
- [x] `docs/adr/README.md` registry row added

## References

- `docs/product/brief-knowledge-base.md`: outcome 5 and the answer to question 6 (#296)
- Acceptance scenarios: `docs/spec/behavior/knowledge-base-asking.feature`
- [ADR-0023](0023-knowledge-base-format.md): the tables this reads
- [ADR-0019](0019-untrusted-source-content.md): framing, validation, escaping
- [ADR-0020](0020-llm-usage-reporting.md): usage reporting
- [ADR-0017](0017-article-text.md): the optional-extra pattern
- [ADR-0018](0018-semver-public-surfaces.md): additive interface changes
- [Model Context Protocol](https://modelcontextprotocol.io/)

---
status: 'accepted'
date: 2026-11-29
decision-makers: [akei9]
---

# ADR-0023: The Knowledge Base — Extracted Mentions in the Store, Rendered to Plain Markdown

## Status history

- 2026-11-30 - proposed by @akei9
- 2026-11-29 - accepted by @akei9 (#278)

## Context

The accepted brief `docs/product/brief-knowledge-base.md` sets the direction after M4: turn
delivered history into linked pages the reader owns. Its answers to questions 1–5 fix the
shape of the design:

| Brief question | Answer |
| --- | --- |
| 1. What gets a page | Organisations, themes and a timeline. An organisation gets a page once it recurs; a watched one always does |
| 2. Derived or edited | Derived from the store; the reader's notes are kept apart |
| 3. Updates | Applied directly, with a change log |
| 4. Retention | Cited articles' records outlive pruning |
| 5. Built from | Delivered articles' stored summaries and reasons |

This ADR decides how. It also answers the brief's questions 7 (untrusted content that
persists) and 8 (cost). Question 6, asking the knowledge base, is left to a later milestone.
The scenarios in `docs/spec/behavior/knowledge-base.feature` (`@AC-kb-1` … `@AC-kb-11`)
were written first.

Two facts constrain the design:

- Pruning deletes `delivered_articles` rows after `retention_days`. Anything derived only at
  render time would vanish with them, against answer 4.
- Recognising organisations takes a model, which costs money and varies between runs. Pages
  rendered by a model on every build could be neither reproducible (`@AC-kb-3`) nor cheap
  (`@AC-kb-7`).

## Decision Drivers

- The pages are reproducible from the store, and rebuilding them is free.
- Each article reaches the model once, ever.
- Citations survive pruning.
- The reader's files are never overwritten.
- Hostile text cannot become markup or links (ADR-0019).
- The format is plain Markdown that opens in any editor (C9).

## Considered Options

1. *A model writes each page from the articles that mention its subject.* Pages would read
   better, but every build costs a call per page, two builds differ, and a statement's source
   is whatever the model chose to say. *Rejected* (`@AC-kb-2`, `-3`, `-7`).
2. *Extract once, render deterministically.* The model is asked once per article which
   organisations it concerns, what it says about each, and which of the reader's interests it
   matches. Its answers are stored. Pages are rendered from them by code. *Chosen.*

## Decision

### The operation

`dailyscout kb build [--config PATH]` builds or updates the knowledge base and exits.
`dailyscout run` does not call it: the reader schedules it, as they schedule `run`. It runs in
two steps.

1. **Extract.** It sends the store's delivered articles that have not been extracted yet to
   the model, oldest first, in batches of `batch_size`, using `model_filter`. It sends at most
   `kb_max_articles_per_build` articles per build. Anything left over is logged and taken by
   the next build. Usage is logged as in a run (ADR-0020).
2. **Render.** It writes every page from the stored extractions. No model is called.

With nothing delivered yet, it says so, writes nothing and exits 0 (`@AC-kb-11`).

### What the model is asked

This is a new non-abstract method on `LLMAdapter`:

```python
def extract_mentions(self, articles: list[NewsArticle], config: dict[str, Any]) -> list[ArticleMentions]
```

It raises `NotImplementedError` by default, and `kb build` reports that the provider does not
support it. The four built-in adapters implement it with a forced tool call. Each article's
title, source, summary and reason are presented as ADR-0019's escaped `<article>` elements.
The answer per article is:

- **`organisations`**: each with a `name` and a one-sentence `statement` of what this article
  says about it.
- **`themes`**: which of the reader's profile `interests` the article concerns.

Answers are validated as ADR-0019 requires: an `article_number` from the call, used once.

- A `name` must be text of at most 80 characters, and a `statement` text of at most 300.
- A theme must equal one of the profile's `interests` exactly.
- Anything else is ignored and logged.

### What is stored

The store gains four tables (schema version 2, migrated in place):

| Table | Holds |
| --- | --- |
| `kb_citations` | `link`, `title`, `source`, `published`, `delivered_at`: the minimal record of every extracted article. `retention_days` never prunes it, so citations outlive history (`@AC-kb-4`). |
| `kb_mentions` | `link`, `kind` (`organisation` or `theme`), `name`, `statement`, `build_id` |
| `kb_extracted` | `link`, `build_id`: one row per article sent, including those with no mentions, so an article reaches the model once (`@AC-kb-7`) |
| `kb_builds` | `id` and `finished_at` of each build that extracted at least one article |

`ArticleStore` gains matching non-abstract methods that raise `NotImplementedError` by default.
A third-party store keeps working, and `kb build` reports that it is unsupported.

### What is rendered

All files are written under `kb_path` (default: `knowledge-base/` beside the store file):

```
index.md                      organisations, themes and months, with counts
organisations/<slug>.md       one statement per citing article, newest first
themes/<slug>.md              the articles matched to that interest, newest first
timeline/<YYYY-MM>.md         that month's articles, linking the pages that cite them
changelog.md                  per build: pages created and changed, and the articles that did it
notes/                        the reader's; never read, written or deleted
.dailyscout-kb.json           the manifest: format version and every file the build owns
```

- **Page threshold.** An organisation gets a page when at least `kb_min_mentions` distinct
  articles (default 3) mention it, or when its name matches an entry of `profile.watch`,
  ignoring case. Names are matched ignoring case. Aliases are not merged.
- **Themes.** Each profile interest with at least one matched article gets a page. With no
  interests, no theme pages are written (`@AC-kb-9`).
- **Statements.** Every statement is followed by its citation, a link to the article with
  its source and date (`@AC-kb-2`). Text from the store is rendered with ADR-0019's Markdown
  escaping, and only `http(s)` links are live (`@AC-kb-8`).
- **Determinism.** Order and slugs are fixed: slugs are lower-case ASCII, and collisions get
  a numeric suffix in name order. No clock is read during rendering. The same store therefore
  yields the same bytes (`@AC-kb-3`).
- **The change log** is derived from `kb_mentions.build_id`, so it is reproducible too. A page
  is *created* in the build where it first crosses the threshold, and *changed* in any later
  build that adds a statement to it (`@AC-kb-6`).

### Ownership

Before writing anything, the build compares the files it is about to write with the
manifest. A file that exists but is not in the manifest is the reader's. The build then stops,
writes nothing, names the file and exits 1 (`@AC-kb-5`). Files in the manifest that are no
longer produced are deleted. `notes/` is never touched.

### Configuration

| Key | Type | Default |
| --- | --- | --- |
| `kb_path` | string | `knowledge-base` directory beside `store_path` |
| `kb_min_mentions` | integer ≥ 1 | `3` |
| `kb_max_articles_per_build` | integer ≥ 1 | `300` |

### Questions 7 and 8

- **Untrusted content that persists (7).** Hostile text enters through stored summaries,
  which the model wrote from source content, and through the model's own extraction answers.
  ADR-0019's three boundaries apply to both:
  - articles are framed as data;
  - answers are validated and length-capped;
  - everything is escaped on render.

  What remains is ADR-0019's accepted risk. A steered statement now persists until the
  article is pruned from the knowledge base by hand, which is a reason to keep every
  statement cited.
- **Cost (8).** A build costs one scoring-sized call per `batch_size` new articles. A daily
  run delivering 10 articles costs two calls per build. A first build over 90 days
  (about 900 articles) is spread over three builds by the default bound, and each build logs
  how many articles are left.

## Consequences

### Positive

- Pages are free to rebuild, identical each time, and each statement is traceable.
- An article costs one extraction, ever.
- The knowledge base can be deleted and rebuilt at any time; the reader's notes survive.
- Third-party adapters and stores keep working without change.

### Negative

- **Statements are one sentence per article**, not synthesised prose. The page is an
  annotated list, not an essay.
- **Aliases are not merged.** "Acme" and "Acme Corp" get separate pages.
- **The `kb_*` tables are not pruned by `retention_days`.** They grow by a few rows per
  article, about 10,000 a year at default settings. This is a deliberate exception to NFR-009
  and needs a PRD amendment.
- **Changing `profile.interests` does not re-extract** articles already processed.
  Re-extraction is a later decision.

### Neutral

- Asking questions of the knowledge base (the brief's question 6) builds on these tables and
  is decided separately.

## Compliance

- [ ] api-contracts §1 (`kb build`), §2 (the three keys), §3.2 (`extract_mentions`) and
      §3.5 (store methods). technical-spec gains a knowledge-base section. data-model gains
      the four tables and schema version 2.
- [ ] PRD records the NFR-009 exception
- [ ] Enforcement mechanism: tests for each `@AC-kb-` scenario without network access,
      including byte-identical rebuilds, the ownership stop, citations after pruning, escaped
      rendering, and that only new articles reach the model
- [x] `docs/adr/README.md` registry row added

## References

- `docs/product/brief-knowledge-base.md`, accepted 2026-11-30; #277
- Acceptance scenarios: `docs/spec/behavior/knowledge-base.feature`
- [ADR-0011](0011-article-store.md): the store
- [ADR-0019](0019-untrusted-source-content.md): framing, validation, escaping
- [ADR-0020](0020-llm-usage-reporting.md): usage reporting
- [ADR-0018](0018-semver-public-surfaces.md): additive interface changes

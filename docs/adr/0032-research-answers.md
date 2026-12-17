---
status: 'accepted'
date: 2026-12-17
decision-makers: [akei9]
---

# ADR-0032: Research Answers — a Planned Search, Figures by Code, Sections and Suggestions, and `kb trends`

## Status history

- 2026-12-17 - proposed (#532)
- 2026-12-17 - accepted under the owner's delegation of 2026-12-17 ("Don't wait on me with
  anything. I know that your judgment will be good. Let's deliver this."), recorded in
  `docs/product/brief-research-assistant.md` (#532)

## Context

ADR-0024 answers a question from the knowledge base in one call: BM25 over the question's
own words selects at most 20 articles, and the model writes at most 12 sentences, each
citing them. The owner's questions (brief, 2026-12-17) need more:

- *"What is gaining popularity in pet health care"* uses words the articles may not:
  companion animals, canine, feline, veterinary practice.
- *"Gaining popularity"* is a comparison over time, which BM25 cannot make and a model
  should not guess from 20 articles.
- *"In different regions … which can I apply in Europe, given the regulatory landscape"*
  needs articles from each region, an answer organised by them, the regulation that
  applies, and a place for advice.

ADR-0031 adds what this needs from the store: topics, places and world areas per article.
The scenarios in `docs/spec/behavior/research-answers.feature` (`@AC-research-1` …
`@AC-research-10`) were written first. Those of `knowledge-base-asking.feature` still hold.

## Decision Drivers

- Every sentence and every suggestion shown cites articles the model was given (C12,
  ADR-0024).
- Figures (counts, periods, areas) are counted by code and shown as such; the model may
  use them but cannot change them.
- Retrieval stays in code and deterministic for a given store, question and plan, so `kb ask`
  and the MCP server agree (ADR-0024).
- Text from articles and from the question is untrusted (ADR-0019); the question may come
  from another program over MCP.
- No new dependency and no second provider.

## Considered Options

1. *Embeddings.* Better recall, but Claude has no embedding endpoint, so every reader would
   need a second provider or a local model, and the store a vector index. *Rejected* (brief,
   out of scope).
2. *Let the model search: a tool loop over `search`.* Several calls per question, an
   unbounded cost, and a selection no one can reproduce. *Rejected.*
3. *One small planning call, then retrieval in code.* The model turns the question into
   search terms, areas and a time frame; code does the rest. *Chosen.*
4. *Ask the model for trends.* A model given 30 articles cannot count a year of them.
   *Rejected:* trends are counted by code, `kb trends`, with no model.

## Decision

### 1. Planning the question

A new setting, `kb_ask_plan`, defaults to `true`. With it, `kb ask` first makes one call,
with `model_filter` (else `model`), through a new non-abstract adapter method:

```python
def plan_question(self, question: str, config: dict[str, Any]) -> QuestionPlan
```

It raises `NotImplementedError` by default; asking then goes on without a plan, and says so
at `INFO`. The four built-in adapters implement it with a forced tool call, `plan_search`,
whose answer is:

| Field | Bound | Meaning |
| --- | --- | --- |
| `terms` | at most 24 strings of at most 40 characters | Words and short phrases an article answering the question would use: synonyms, narrower and broader terms, names of rules and bodies, in English and in the question's language |
| `areas` | a subset of ADR-0031's seven areas | The areas the question asks about or compares |
| `focus_area` | one of the seven, or null | The area the reader wants to apply what they learn to |
| `since_days` | an integer from 1 to 3650, or null | How recent the articles should be: e.g. 365 for "current", null when the question sets no time |
| `wants_suggestions` | boolean | Whether the question asks what to do, apply or consider |

The question is framed as an escaped `<question>` element (ADR-0024). Each field is
validated: a term outside its bound, an unknown area or an out-of-range number is dropped and
logged. The plan can only steer which stored articles are selected; it cannot add one. A
failed call or an unusable answer is logged, and asking goes on with the question's own
words, as ADR-0024 (`@AC-research-2`). The call's usage is recorded as `kb ask` (ADR-0020,
ADR-0026).

With `kb_ask_plan: false`, no plan is made, and a question that shares no word with the
store still costs nothing (`@AC-research-10`).

### 2. Selecting the articles

Selection stays pure and deterministic (`kb/select.py`), given the documents, the question
and the plan:

- **Documents** gain each article's topics and places with their statements, its areas,
  and, for a kept article (ADR-0031), its feed snippet while retained.
- **Terms.** BM25 scores the question's tokens at weight 1 and the plan's other tokens at
  weight ½, so the question's own words still count most (`@AC-research-1`).
- **Organisations** named in the question still come first (ADR-0024).
- **Recency.** With `since_days`, articles seen within that many days come before older
  ones; within each group, score decides (`@AC-research-3`).
- **Balance.** When the plan names two or more areas, or a focus area and another, each of
  those areas is given an equal share of the slots, filled by score from the articles
  concerning it. Slots an area cannot fill go to the best remaining articles
  (`@AC-research-4`).
- **Bound.** `kb_ask_max_articles` now defaults to 30, since an answer may cover several
  areas.

`search`, over MCP and in code, applies the same plan when one is given, and the question's
words otherwise.

### 3. Figures, counted by code

From the selected articles, code computes:

- how many there are, and the earliest and latest date they were read;
- how many concern each area, and which areas the plan named have none;
- the topics named most often among them, with counts.

These are given to the model in a `<figures>` element, after the articles, with the topic
names escaped. They are shown to the reader as one line before the sources
(`@AC-research-5`).

### 4. The answer: sections and suggestions

`answer_question` keeps its signature. Its tool answer becomes:

- `answerable`: a boolean;
- `sections`: at most 6, each with a `heading` of at most 80 characters and `sentences`
  (each `text` of at most 400 characters with its `articles`); at most 24 sentences in all;
- `suggestions`: at most 5, each a `text` of at most 400 characters with its `articles`.

The prompt tells the model to:

- organise the findings in sections, by area when the question compares areas;
- use only the articles for findings;
- write suggestions only when the plan's `wants_suggestions` is true, or the question asks
  for them;
- build each suggestion on cited articles, including what they say about rules in the focus
  area;
- never present a suggestion as legal, medical or veterinary advice.

Validation is ADR-0024's, applied to every sentence and every suggestion: citations must
come from this call, and a sentence or suggestion left with none is dropped and logged
(`@AC-research-6`). A heading must be one line of text within its bound, or the section is
shown without one. A section left with no sentence is dropped. `KBAnswer` gains `sections`
and `suggestions`, and keeps `sentences` as all sections' sentences in order, so code
written for ADR-0024 keeps working. An adapter whose answer has only `sentences` is shown
as one section without a heading.

### 5. What is shown

`kb ask` prints plain text, with control characters removed as before:

```
<heading>
<sentence> [1, 2]
...

Suggestions (Daily Scout's inference from the cited articles, not statements made by them):
- <suggestion> [3, 5]

Based on 24 articles read 2026-09-14 to 2026-12-16: Europe 9, North America 11,
Asia-Pacific 4. No articles concern Latin America and the Caribbean.

Sources:
[1] <title> — <source>, delivered 2026-12-10 (Europe)
    <link>
```

A kept article is listed as "read" rather than "delivered". `kb ask --format markdown`
prints the same as Markdown, escaped as ADR-0023's pages are, for a reader who keeps the
answer; the default is `text`.

### 6. Trends: `dailyscout kb trends`

```
dailyscout kb trends [--since 90d] [--about TEXT] [--area AREA] [--limit 15] [--config PATH]
```

No model is called (`@AC-research-7`). For a window W (`--since`, default 90 days), code
counts, per topic and per organisation, the distinct articles read in the last W and in the
W before. A topic or organisation is listed when at least 2 articles in the last W name it.
They are ranked by the rise (recent minus earlier), then by the recent count, then by name.
Each line shows both counts and the rise as a signed number, so nothing depends on colour or
arrows (C6). It is followed by its three most recent articles, with source, date and link.

- `--about TEXT` counts only the articles that TEXT's words select, with no plan.
- `--area AREA` counts only the articles concerning that area (`@AC-research-8`).

Exit 0 with a result, or with "nothing has risen" when nothing is listed; 1 with no
knowledge base built, or on a configuration or store failure.

### 7. The MCP server

- `ask` returns the sections, suggestions, figures and cited articles, plus the flattened
  `sentences` as before.
- `search` accepts the same arguments and returns each article's topics, places and areas.
- A new tool, `trends`, takes `since_days`, `about`, `area` and `limit`, and returns what
  `kb trends` prints, as data (`@AC-research-9`).

Every tool stays read-only by construction (ADR-0024), and its description states that
results contain third-party text.

## Consequences

### Positive

- Questions that use other words than the articles still find them, for one small call.
- Answers are organised, state what they rest on in figures no model wrote, and may advise,
  with every piece of advice traceable to its sources.
- "What is rising" is answered by counting, for free, from the whole store.

### Negative

- **Every question now costs a planning call by default,** even one the store cannot
  answer. It is small (`model_filter`, a short prompt and answer), and `kb_ask_plan: false`
  removes it.
- **Answers are longer and cost more:** up to 30 articles and 24 sentences instead of 20
  and 12.
- **Suggestions are only as good as the articles behind them.** The label says so; the
  citations let the reader check.
- **Trends count names.** Synonymous topics are counted apart (ADR-0031).

### Neutral

- A store built before ADR-0031 has no topics or places: planning and sections still help,
  areas and trends grow as new articles are extracted.

## Compliance

- [ ] api-contracts §2: `kb_ask_plan`, the new `kb_ask_max_articles` default; §4: `kb ask
  --format`, `kb trends`; the adapter interface gains `plan_question`; the MCP tools.
- [ ] technical-spec: the asking section.
- [ ] Enforcement mechanism:
  - a test for each `@AC-research-` scenario, offline;
  - a test that a suggestion or sentence citing nothing is never rendered;
  - a test that the figures do not depend on the model's answer;
  - a test that `search` and `ask` select the same articles for the same plan;
  - a test that the trend ranking is deterministic.
- [ ] `docs/adr/README.md` registry row added

## References

- Brief: `docs/product/brief-research-assistant.md`
- Acceptance scenarios: `docs/spec/behavior/research-answers.feature`
- [ADR-0019](0019-untrusted-source-content.md): untrusted content
- [ADR-0024](0024-asking-the-knowledge-base.md): asking, which this extends
- [ADR-0031](0031-knowledge-base-coverage.md): topics, places and areas

# Data Model: Daily Scout

**Version:** 1.0 | **Status:** Draft | **Last Updated:** 2026-09-07
**Tech Spec Reference:** [docs/spec/technical-spec.md §4](./technical-spec.md)

> **Brownfield baseline.** Records the model as it exists at v0.4.0.
>
> **There is no persistence layer.** No database, no ORM, no migrations, no cache, no file
> store. The single entity below lives in memory for the duration of one CLI invocation and
> is discarded on exit. This document therefore has no schema, indexing or migration
> section — writing one would describe a system that does not exist.

## 1. Entity Relationship Diagram

One entity, no relationships.

```mermaid
erDiagram
    NEWSARTICLE {
        str  title           "from feed"
        str  link            "from feed; dedup key"
        str  description     "html-stripped, truncated to 500"
        str  published       "raw feed string, unparsed"
        str  source          "feed name"
        str  region          "feed file grouping key"
        int  relevance_score "LLM, default 0"
        str  category        "LLM, nullable"
        str  reasoning       "LLM, nullable"
        str  summary         "LLM, nullable"
    }
```

## 2. Entity Definitions

### 2.1 Entity: NewsArticle

`src/dailyscout/models.py` — a plain `@dataclass`. Not frozen, no `__slots__`, no
validators, no `__post_init__`.

| Field | Type | Default | Written by | Notes |
|---|---|---|---|---|
| `title` | `str` | — | source | Also the secondary dedup key, lowercased and stripped |
| `link` | `str` | — | source | Primary dedup key; `""` when the feed entry has none |
| `description` | `str` | — | source | HTML stripped, then truncated to 500 characters |
| `published` | `str` | — | source | Raw feed string, or `"Unknown"`; never parsed into a datetime |
| `source` | `str` | — | source | Feed `name` from the feed file |
| `region` | `str` | — | source | Top-level key in the feed file (`APAC`, `EMEA`, `US/NORAM`) |
| `relevance_score` | `int` | `0` | LLM filter | Tool schema constrains `0..10`; runtime does not |
| `category` | `Optional[str]` | `None` | LLM filter | Documented `Tech \| Business \| Skip`; unconstrained at runtime |
| `reasoning` | `Optional[str]` | `None` | LLM filter | Never rendered in any delivery payload |
| `summary` | `Optional[str]` | `None` | LLM summarise | Falls back to `description[:200] + "…"` |

**Two distinct timestamps are conflated.** `published` retains the feed's raw string for
display, while the *filtering* decision uses feedparser's parsed `published_parsed` tuple,
which is never stored on the entity. An article kept because it had no `published_parsed`
therefore carries no evidence of that in the model.

### 2.2 Lifecycle

```
RSSSource.fetch()            → NewsArticle(source fields set, LLM fields default)
LLMAdapter.filter_and_categorize() → relevance_score, category, reasoning set in place;
                               list filtered, sorted desc by score, truncated to top_n
LLMAdapter.generate_summaries()    → summary set in place (guaranteed non-None on return)
DeliveryAdapter.format_message()   → read-only projection into a platform payload
```

Every mutation is **in place** on the same objects; no stage copies or reconstructs.

## 3. Key Invariants

1. Source fields are always populated; LLM fields are populated only after their stage runs.
2. After `filter_and_categorize`: every returned article has `category != "Skip"` and
   `relevance_score >= min_relevance_score`, and the list is sorted descending and no longer
   than `top_n_stories`.
3. After `generate_summaries`: `summary is not None` for every returned article.
4. Uniqueness by `link`, then by normalised `title`, holds **within a single invocation
   only**. There is no cross-run identity, so the same article recurs across overlapping
   windows.
5. Rendering recognises only `Tech` and `Business`; anything else is dropped from the body.

## 4. Enum Definitions

`category` is the only enum-like field, and it is **not an enum in code** — a bare
`Optional[str]`. The constraint `["Tech", "Business", "Skip"]` is declared in each LLM
adapter's tool schema (and omitted from Gemini's bounds for `score`), and is enforced
nowhere at runtime.

[ADR CANDIDATE: promote `category` to a real enum, or accept the string contract explicitly.]

## 5. Soft Delete Strategy

Not applicable — nothing is stored.

## 6. Migration Strategy

Not applicable at v0.4.0. **Any future persistence introduces this section**, and the schema
plus its migration approach would be an ADR-level decision rather than a spec detail.

## 7. Data Validation Rules

**There are none.** No field is validated at construction, and config values that bound the
model (`min_relevance_score`, `top_n_stories`) are neither range-checked nor type-checked.
The only effective constraints are the LLM tool schemas, which are advisory: a
non-conforming model response is caught by a broad `except` that skips the batch.

## 8. Revision History

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-09-07 | Initial brownfield baseline for v0.4.0. |

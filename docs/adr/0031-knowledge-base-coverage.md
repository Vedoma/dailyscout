---
status: 'accepted'
date: 2026-12-17
decision-makers: [akei9]
---

# ADR-0031: Knowledge-Base Coverage and Key Information — Kept Articles, Topics and Places

## Status history

- 2026-12-17 - proposed (#530)
- 2026-12-17 - accepted under the owner's delegation of 2026-12-17 ("Don't wait on me with
  anything. I know that your judgment will be good. Let's deliver this."), recorded in
  `docs/product/brief-research-assistant.md` (#530)

## Context

The brief `docs/product/brief-research-assistant.md` asks the knowledge base to answer
questions about trends and regions in a field. ADR-0023 built it to remember the digest:

- **It learns from delivered articles only.** A daily run scores every new article, keeps
  those scoring at least `min_relevance_score` outside `Skip`, and delivers the best
  `top_n_stories`. The others are scored, paid for and forgotten. With a digest of 6–10
  stories a day, a field's knowledge base grows by a sample of what was judged relevant.
- **It keeps organisations and the profile's interests.** Neither says what an article is
  about (a treatment, a technology, a rule) or where it happens. "What is gaining
  popularity" needs the first, counted over time; "in different regions" needs the second.

The scenarios in `docs/spec/behavior/knowledge-base-coverage.feature` (`@AC-kbinfo-1` …
`@AC-kbinfo-9`) were written first.

## Decision Drivers

- A reader who does not opt in sees no change in a run, a digest, a cost or a store.
- What is extra must stay bounded per run and per build, at a cost the reader controls.
- Each article still reaches the extraction model once (ADR-0023).
- A kept article must never be delivered, in any schedule.
- Areas are computed by code, so the same place is always in the same area.
- Hostile text cannot become markup or links (ADR-0019).

## Considered Options

1. *Summarise and deliver more articles.* That makes digests longer, which readers did not
   ask for, and summaries cost a call per batch. *Rejected.*
2. *Keep the relevant articles a digest leaves out, unsummarised, and extract from them.*
   The scoring is already paid for; the extra cost is extraction, bounded by
   `kb_max_articles_per_build`. *Chosen.*
3. *Let the model name each article's world area.* Areas would drift between builds and
   models, and borders are not the model's to draw. *Rejected:* the model names places, and
   code maps places to areas.
4. *Free-form "facts" per article.* They would duplicate the statements already stored with
   each organisation, topic and place. *Rejected.*

## Decision

### Which articles reach the knowledge base: `kb_scope`

A new setting, `kb_scope`, takes `"delivered"` (default) or `"kept"`.

- **`delivered`** keeps today's behaviour exactly (`@AC-kbinfo-2`).
- **`kept`**, on a daily schedule: the run scores as before, takes its digest from the top
  `top_n_stories` exactly as before, and **keeps** the next relevant articles, up to
  `collect_max_per_run` (default 30). They are recorded after the digest is delivered and
  recorded. They are not summarised, so they cost nothing beyond the scoring already done
  (`@AC-kbinfo-1`). The adapters' order of relevant articles is by score, so the digest is
  the same articles as with `delivered`. A kept article is still scored again by a later
  run whose window includes it, as today, so it can still make a later digest. An article
  already kept or delivered is not kept twice.
- **`kept`**, on a weekly or monthly schedule: every run already collects its relevant
  articles, summarised (ADR-0025). The knowledge base learns from those collected articles
  as well as the delivered ones, and nothing more is recorded.

Kept articles are stored in `collected_articles` with a new column `kept_only` set to 1.
`collected_since`, which a scheduled delivery takes from, skips them, and so does every
report. So no digest, daily or scheduled, can carry one, including after the reader changes
schedule (`@AC-kbinfo-3`). They are pruned with the rest of the history after
`retention_days` (`@AC-kbinfo-9`).

`kb build` with `kb_scope: "kept"` takes pending articles from delivered and collected
articles alike, oldest first, once per link, within `kb_max_articles_per_build`. An
unsummarised article is presented to the model with its feed snippet in place of a summary.
With `delivered`, only delivered articles are pending, as before. A kept article that a
later run delivers is marked delivered in the knowledge base by the next build.

### What is kept about each article: topics and places

The extraction answer per article (ADR-0023) gains two lists:

- **`topics`**: at most 5 things the article is about (a technology, a treatment, a
  product category, a practice, a rule or policy), each a short noun phrase in English of
  at most 60 characters, with a one-sentence `statement` of at most 300 characters of what
  the article says about it.
- **`places`**: at most 5 places the article concerns, each a country's usual English short
  name, `European Union`, or `Worldwide`, of at most 60 characters, with a one-sentence
  `statement` of at most 300 characters of what happens there.

They are validated as organisations are (ADR-0019): text within its bound, once per name
ignoring case, at most 5 of each; anything else is ignored and logged, and the rest of the
answer counts (`@AC-kbinfo-6`). They are stored as `kb_mentions` of kind `topic` and `place`
(`@AC-kbinfo-4`). Articles extracted before this decision keep what they have and are not
sent again (`@AC-kbinfo-8`).

### Areas, by code

`kb/areas.py` ships a table from place names (and common aliases such as `USA`, `UK`, `EU`,
`South Korea`) to one of seven areas:

`Europe`, `North America`, `Latin America and the Caribbean`, `Asia-Pacific`,
`Middle East and North Africa`, `Sub-Saharan Africa`, `Worldwide`.

Names match ignoring case and surrounding whitespace. A place the table does not know is
kept under its own name and belongs to no area (`@AC-kbinfo-5`). An article's areas are the
areas of its places.

### What is stored

Schema version 7, migrated in place:

| Change | Why |
| --- | --- |
| `kb_mentions.kind` accepts `topic` and `place` (the table is rebuilt, its rows copied) | SQLite cannot alter a `CHECK` constraint |
| `kb_citations` gains `region` (the source's region key) and `delivered` (1, or 0 for a kept article) | An answer says "delivered" only of what was delivered |
| `collected_articles` gains `kept_only` (default 0) | Keeps kept articles out of every digest and report |

`ArticleStore` gains `record_kept(articles, at)`, non-abstract, raising
`NotImplementedError` by default. A store without it makes `kb_scope: "kept"` fail the run's
start-up check with a message naming the store, as `delivery_schedule` does (ADR-0025).

### What is rendered

- **`topics/<slug>.md`** for each topic named by at least `kb_min_mentions` distinct
  articles: its articles newest first, each with what it says about the topic. Topic names
  are grouped ignoring case and spacing; the page takes the most frequent spelling.
- **`areas/<slug>.md`** for each area with at least one article: its places with their
  article counts, then its articles newest first, each with what it says happens there.
- **`index.md`** gains Topics and Areas sections, with counts (`@AC-kbinfo-7`).
- The manifest's format version is raised; files it owns from the earlier format are kept
  or rewritten as before, and `notes/` is never touched.

## Consequences

### Positive

- With one setting, the knowledge base learns from every relevant article a run scored,
  for the price of extraction alone.
- Topics make trends countable and areas make regions comparable, both without a model at
  question time (ADR-0032).
- A reader who does not opt in sees no change.

### Negative

- **Extraction costs more.** A kept article costs one extraction, about the same tokens as a
  delivered one, and each answer is longer by its topics and places. `collect_max_per_run`
  and `kb_max_articles_per_build` bound it.
- **Unsummarised articles are thinner.** Extraction from a feed snippet and the scoring
  reason says less than from a summary.
- **Topics are the model's words.** "Telemedicine" and "telehealth" are two topics; the
  page threshold and the counting in ADR-0032 work on names, not meanings.
- **The area table needs upkeep** when names change.

### Neutral

- Kept articles are visible to `kb ask` and `kb trends` but never to `report`, which reports
  what was delivered.

## Compliance

- [ ] api-contracts §2: `kb_scope`; the store interface gains `record_kept`.
- [ ] data-model: schema version 7.
- [ ] technical-spec: the knowledge-base section gains kept articles, topics, places, areas
  and their pages.
- [ ] Enforcement mechanism:
  - a test for each `@AC-kbinfo-` scenario;
  - a test that the digest is the same articles with `kept` as with `delivered`;
  - a migration test from a schema-6 store with extractions;
  - a test that every area in the table is one of the seven.
- [ ] `docs/adr/README.md` registry row added

## References

- Brief: `docs/product/brief-research-assistant.md`
- Acceptance scenarios: `docs/spec/behavior/knowledge-base-coverage.feature`
- [ADR-0019](0019-untrusted-source-content.md): untrusted content
- [ADR-0023](0023-knowledge-base-format.md): the knowledge base, which this extends
- [ADR-0025](0025-scheduled-delivery.md): collection and scheduled delivery

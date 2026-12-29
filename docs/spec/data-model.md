# Data Model: Daily Scout

**Version:** 1.26 | **Status:** Draft | **Last Updated:** 2026-12-30
**Tech Spec Reference:** [docs/spec/technical-spec.md §4](./technical-spec.md)

> **Brownfield baseline.** Began as the model at v0.4.0 and is kept true as changes fold in;
> persistence (§5–§6) post-dates that tag (CHANGE-0002).
>
> Delivered articles are **persisted** in a SQLite store (ADR-0011, technical-spec §4.3).
> The entity below is unchanged in shape; the store records it rather than replacing it.

## 1. Entity Relationship Diagram

<!-- AMENDED: AMEND-2026-11-27-08 -->
One in-memory entity, `NewsArticle`. Once delivered it is persisted as a `delivered_articles`
row belonging to one `runs` row (deleting a run cascades to its articles), alongside a
single-row `schema_version` table.

<!-- AMENDED: AMEND-2026-11-30-02 -->
The four `kb_*` tables hold what the knowledge base is built from (ADR-0023). They are keyed
by article `link`, not by `delivered_articles.id`, because they outlive it:
`kb_citations` is the minimal record of each article sent for extraction, `kb_extracted`
marks each such article so it is sent once, `kb_mentions` holds each organisation
(`kind = 'organisation'`, with a one-sentence `statement`) or interest (`kind = 'theme'`)
extracted from it, unique per `(link, kind, name)`, and `kb_builds` each build that sent at
least one article. <!-- AMENDED: AMEND-2026-12-17-01 --> Since version 7 (ADR-0031) a mention may also be a
`topic` or a `place`, each with a statement, and `kb_citations` has the source's `region`
and `delivered` (0 for an article kept but never delivered).

<!-- AMENDED: AMEND-2026-12-03-03 -->
For scheduled delivery (ADR-0025), `collected_articles` holds what a run on any schedule
but `daily` <!-- AMENDED: AMEND-2026-12-30-02 --> collected, with every `NewsArticle` field and `collected_at`, keyed by an id and indexed by
`link` and `collected_at`. `deliveries` logs every delivery, `articles` being how many it
held (0 for an empty one that closed a period). Neither references `runs`: a collected
article may never be delivered, and an empty delivery has no run. <!-- AMENDED: AMEND-2026-12-17-01 -->
Since version 7 a collected row with `kept_only = 1` is a kept article (ADR-0031): no
summary, never delivered or reported.

<!-- AMENDED: AMEND-2026-12-04-03 -->
`usage_ledger` (ADR-0026) holds one row per model each time `run`, `kb build` or `kb ask`
used one: `recorded_at`, `command`, `model`, `calls`, `input_tokens`, `output_tokens` and
`calls_without_counts`, indexed by `recorded_at`. It references nothing and holds no money.
<!-- AMENDED: AMEND-2026-12-04-16 --> Since version 6 each row has a `kind`, `model` (the
default) or `source`, and a `unit`: a paid source's row (ADR-0028) holds the source's name in
`model`, its unit (such as `post_read`) in `unit` and the count in `calls`.

<!-- AMENDED: AMEND-2026-12-25-01 -->
Since version 8, five tables serve the reader's stakes. `impacts` holds one row per event
and stake (ADR-0034), and `impact_articles` the link, title, source and date of each article
reporting it, deleted with it. `impacts.repeats` names an earlier impact and is deliberately
not a foreign key: when that one is pruned, the row must still read as a repeat.
`impact_checks` holds the outcome for each article marked for a stake, keyed by link, with
the whole article as JSON only while `outcome` is `pending`. `coverage` holds one row per run
(ADR-0036), its counts and its sources as JSON. `scored_links` holds the links scored as
irrelevant and what they were judged by (ADR-0035), or `seen` for
one that will be scored again, so that the statement of what was checked counts it once. In memory they are `Impact`,
`ImpactCheck`, `Coverage` and `SourceCheck` in `dailyscout.models`. <!-- AMENDED: AMEND-2026-12-27-03 --> `Briefing`
holds what one message says (ADR-0035) and is never stored. <!-- AMENDED: AMEND-2026-12-30-01 --> When an impact that was
only possible has happened, and the reader was not told of it, its `repeats` is set to the new
impact (`Impact.replaces`, not stored): it becomes a report of that.

```mermaid
erDiagram
    RUNS ||--o{ DELIVERED_ARTICLES : "delivered in"
    RUNS {
        int  id           "primary key"
        text delivered_at "ISO-8601"
    }
    DELIVERED_ARTICLES {
        int  id           "primary key"
        int  run_id       "runs.id, ON DELETE CASCADE"
        text link         "NOT NULL, indexed"
        text delivered_at "NOT NULL, indexed"
        text other_fields "every NewsArticle field, text included"
    }
    SCHEMA_VERSION {
        int  version      "8"
    }
    USAGE_LEDGER {
        int  id           "primary key"
        text recorded_at  "NOT NULL, indexed"
        text command      "run, kb build or kb ask"
        text model        "NOT NULL"
        int  tokens       "calls, input, output, without counts"
    }
    COLLECTED_ARTICLES {
        int  id           "primary key"
        text link         "NOT NULL, indexed"
        text collected_at "NOT NULL, indexed"
        text other_fields "every NewsArticle field, text included"
    }
    DELIVERIES {
        int  id           "primary key"
        text delivered_at "NOT NULL"
        int  articles     "0 for an empty delivery"
    }
    IMPACTS ||--o{ IMPACT_ARTICLES : "reported by"
    IMPACTS {
        int  id        "primary key"
        text found_at  "NOT NULL, indexed"
        text stake     "the stake's name"
        text level     "direct or possible"
        int  confirmed "1 when the quote was found"
        text effect    "NOT NULL"
        text quote     "empty when not confirmed"
        int  repeats   "an earlier impact, not a foreign key"
        text told_at   "empty until told"
        text told_by   "alert or digest"
    }
    IMPACT_ARTICLES {
        int  impact_id    "impacts.id, ON DELETE CASCADE"
        text link         "NOT NULL"
        text other_fields "title, source, published"
    }
    IMPACT_CHECKS {
        text link       "primary key"
        text checked_at "NOT NULL, indexed"
        text stakes     "JSON list of names"
        text outcome    "impact, aside or pending"
        text reason     "why it was set aside"
        text article    "JSON, only while pending"
    }
    COVERAGE {
        int  id      "primary key"
        text at      "NOT NULL, indexed"
        text counts  "JSON"
        text sources "JSON"
    }
    SCORED_LINKS {
        text link        "primary key"
        text scored_at   "NOT NULL, indexed"
        text fingerprint "NOT NULL"
    }
    KB_BUILDS ||--o{ KB_EXTRACTED : "sent in"
    KB_BUILDS ||--o{ KB_MENTIONS : "extracted in"
    KB_BUILDS {
        int  id          "primary key"
        text finished_at "ISO-8601"
    }
    KB_CITATIONS {
        text link         "primary key"
        text title        "NOT NULL"
        text source       "NOT NULL"
        text published    "NOT NULL"
        text delivered_at "NOT NULL"
    }
    KB_EXTRACTED {
        text link     "primary key"
        int  build_id "kb_builds.id"
    }
    KB_MENTIONS {
        text link      "NOT NULL"
        text kind      "organisation or theme"
        text name      "NOT NULL"
        text statement "empty for a theme"
        int  build_id  "kb_builds.id"
    }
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
        str  text            "feed or page, nullable"
        list stakes          "LLM, names of stakes, default empty"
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
| `description` | `str` | — | source | HTML stripped, then truncated to 500 characters; Hacker News states points and comments first |
| `published` | `str` | — | source | Raw feed string (Hacker News and X: ISO 8601; papers: the listing time, `YYYY-MM-DDTHH:MM:SSZ`), or `"Unknown"`; never parsed into a datetime |
| `source` | `str` | — | source | Feed `name` from the feed file; `"Hacker News"` for that source; `"X · @<username>"` for X (ADR-0028); the catalog's name for a paper, such as `"arXiv"` or `"ChemRxiv"` (ADR-0030) |
| `region` | `str` | — | source | Top-level key in the feed file (`APAC`, `EMEA`, `US/NORAM`); `"Global"` for Hacker News; `"X"` for X; the discipline's name for a paper, such as `"Chemistry"` |
| `relevance_score` | `int` | `0` | LLM filter | Tool schema constrains `0..10`; runtime does not |
| `category` | `Optional[str]` | `None` | LLM filter | Documented `Tech \| Business \| Skip`; unconstrained at runtime |
| `reasoning` | `Optional[str]` | `None` | LLM filter | Shown in period reports; not in delivery payloads (ADR-0013) |
| `summary` | `Optional[str]` | `None` | LLM summarise | Falls back to `description[:200] + "…"` |
| `text` | `Optional[str]` | `None` | source, or article-text step | The article's own text, capped at `article_text_max_chars`: the feed entry's content when it carries one (ADR-0027), else the page's with `fetch_article_text` (ADR-0017); a paper's abstract (ADR-0030). Stored with the article (ADR-0027) |
| `stakes` | `list[str]` | `[]` | LLM filter | Names of the reader's stakes it may concern, whatever its score (ADR-0034) <!-- AMENDED: AMEND-2026-12-25-03 --> |

**Two distinct timestamps are conflated.** `published` retains the feed's raw string for
display, while the *filtering* decision uses feedparser's parsed `published_parsed` tuple
<!-- AMENDED: AMEND-2026-12-17-09 --> (or, without one, `updated_parsed`), which is never stored on the
entity. An article kept because it had neither therefore carries no evidence of that in the
model.

### 2.2 Lifecycle

```
SourceAdapter.fetch()              → NewsArticle(source fields set, LLM fields default);
                                     a source list is merged first (technical-spec §2.3)
ArticleStore.has_delivered()       → articles whose link was already delivered dropped
                                     (text already set from a feed entry's content, ADR-0027)
LLMAdapter.filter_and_categorize() → relevance_score, category, reasoning set in place;
                                     list filtered, sorted desc by score, truncated to top_n
add_substack_text()                → with SUBSTACK_SID, Substack posts' text replaced by the
                                     full post (technical-spec §2.4)
watch_videos()                     → with youtube_video_analysis, the best-scored videos'
                                     text set to the video model's account
add_article_text()                 → text set in place on survivors whose page was read;
                                     only with fetch_article_text (technical-spec §2.4)
LLMAdapter.generate_summaries()    → summary set in place (guaranteed non-None on return)
DeliveryAdapter.format_message()   → read-only projection into a platform payload
ArticleStore.record_delivery()     → persisted after a successful deliver(); prune() follows

On any delivery_schedule but daily (ADR-0025, ADR-0035):
ArticleStore.has_collected()       → articles already collected are dropped as well
LLMAdapter.filter_and_categorize() → truncated to collect_max_per_run instead of top_n
ArticleStore.record_collection()   → the summarised articles kept as collected
ArticleStore.collected_since()     → when a delivery is due: the period, best first;
                                     its first top_n go to format_period_message(),
                                     then record_delivery(); or record_empty_delivery()
```

Within a run every mutation is **in place** on the same objects. The report path is the
exception: `ArticleStore.delivered_between()` reconstructs `NewsArticle`s from stored rows,
with missing values read back as `""` or `0`.

<!-- AMENDED: AMEND-2026-11-30-06 -->
After delivery, outside any run, `dailyscout kb build` reads delivered articles back with
`ArticleStore.kb_pending()`, records what `LLMAdapter.extract_mentions()` returns with
`kb_record_build()`, and renders from `kb_snapshot()` (§1; technical-spec §2.8). It never
changes a `delivered_articles` row.

<!-- AMENDED: AMEND-2026-12-01-02 -->
Asking the knowledge base (ADR-0024) reads `kb_snapshot()` and, for the articles still in
history, their `summary` and `reasoning` through `ArticleStore.kb_article_texts()`.
<!-- AMENDED: AMEND-2026-12-04-03 --> It writes only its usage to `usage_ledger`; the MCP
server's `ask` writes nothing.

## 3. Key Invariants

1. Source fields are always set, though `link` and `title` may be empty strings when a feed
   entry lacks them; LLM fields are populated only after their stage runs.
2. After `filter_and_categorize`: every returned article has `category != "Skip"` and
   `relevance_score >= min_relevance_score`, and the list is sorted descending and no longer
   than `top_n_stories`.
3. After `generate_summaries`: `summary is not None` for every returned article.
4. Within a run, the source enforces uniqueness by `link`, then by normalised `title`; a
   source list applies the same rule across its sources, first-listed winning. Across
   runs, an article whose non-empty `link` was already delivered, and not yet pruned, is
   dropped; title-only duplicates and link-less articles can still recur.
5. Rendering gives `Tech` and `Business` their own sections and puts anything else,
   including `None`, under *Other*; no article passed to a delivery adapter is left out.
   <!-- AMENDED: AMEND-2026-11-27-14 -->

## 4. Enum Definitions

<!-- AMENDED: AMEND-2026-11-29-08 -->
`category` is the only enum-like field, and it is **a string by design** (ADR-0022): an
`Optional[str]`, not an enum. Three values carry meaning — `Skip` excludes the article
from the digest, `Tech` and `Business` get their own sections — and any other string, or
`None`, is valid, stored as given and rendered under *Other* (§3, rule 5). Matching is
case-sensitive.

Each built-in adapter's tool schema asks the model for `["Tech", "Business", "Skip"]`; that
steers the model and is not enforced. At runtime a model's answer is checked only as ADR-0019
requires: an entry whose category is not a string, or whose score is not a number from 0 to
10, is ignored (technical-spec §2.4). A new meaningful value needs an ADR.

## 5. Retention

<!-- AMENDED: AMEND-2026-12-04-07 -->
Delivered articles are retained for `retention_days` (default **365**; 90 before ADR-0027),
then hard-deleted, with their text.
There is no soft delete: the store exists to answer "have I shown this?", and a tombstone
would answer it just as well while growing without bound.

Pruning runs automatically after a successful delivery, and, on any schedule but `daily`,
<!-- AMENDED: AMEND-2026-12-30-02 --> after every run that ends without error (ADR-0025), and removes only records strictly
older than the bound. A run whose articles have all been pruned is removed with them.

<!-- AMENDED: AMEND-2026-11-30-02 -->
**The `kb_*` tables are not pruned** (ADR-0023): they keep a few rows per delivered article,
so that citations outlive history. This is a deliberate exception to bounded growth.

<!-- AMENDED: AMEND-2026-12-03-03 -->
Collected articles and `usage_ledger` rows are pruned by the same bound. The `deliveries` log is pruned too, except
its latest row, which is kept whatever its age so that a schedule always knows its last
delivery. <!-- AMENDED: AMEND-2026-12-25-01 --> The impact, coverage and scored-link tables are pruned by the
same bound, and scored links after 30 days at the latest.

## 6. Schema Versioning

<!-- AMENDED: AMEND-2026-11-30-02, AMEND-2026-12-03-03, AMEND-2026-12-04-03, AMEND-2026-12-25-01 -->
The store records a schema version from its first release; the current version is **8**. An
older file is **migrated in place** on open, in one transaction: the tables of every later
version are created (the `kb_*` tables for 2, `collected_articles` and `deliveries` for 3,
`usage_ledger` for 4, the five impact tables for 8), the `text` column is added to `delivered_articles` and
`collected_articles` where missing (5), and `kind` and `unit` to `usage_ledger` (6),
`region` and `delivered` to `kb_citations` and `kept_only` to `collected_articles` (7, which
also rebuilds `kb_mentions` to accept topics and places), `deliveries` is filled with one row per existing run, and the version is updated. No existing
row changes. A file written by a newer version is **refused with an error** rather than
misread.

There is no general migration framework: every step adds tables, or, from 5, a column a
table lacks.

## 7. Data Validation Rules

<!-- AMENDED: AMEND-2026-11-27-08 -->
No field of `NewsArticle` is validated at construction. The configuration values that bound
the model are validated when the configuration loads: `top_n_stories` must be an integer of
at least 1 and `min_relevance_score` an integer from 0 to 10. The LLM tool schemas remain
advisory: a non-conforming model response is caught by a broad `except` that skips the
batch.

## 8. Revision History

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-09-07 | Initial brownfield baseline for v0.4.0. |
| 1.1 | 2026-09-16 | CHANGE-0002: retention replaces the soft-delete section, schema versioning replaces the migration section, and the model is now durable. |
| 1.26 | 2026-12-30 | AMEND-2026-12-30-02: §1, §3, §5 — wording corrected in the CHANGE-0018 audit. |
| 1.25 | 2026-12-30 | AMEND-2026-12-30-01: §1 — a possible impact that has happened becomes a report of it (#632). |
| 1.24 | 2026-12-27 | AMEND-2026-12-27-03: (CHANGE-0018): §1 — `Briefing`. |
| 1.23 | 2026-12-25 | AMEND-2026-12-25-03: (CHANGE-0018): §1, §2.1 — `NewsArticle.stakes`. |
| 1.22 | 2026-12-25 | AMEND-2026-12-25-01: (CHANGE-0018): §1, §5, §6 — schema version 8. |
| 1.21 | 2026-12-17 | AMEND-2026-12-17-09: (CHANGE-0017): §2.1 — the update time dates an item without a publication time. |
| 1.20 | 2026-12-17 | AMEND-2026-12-17-01: (CHANGE-0017): §1 — schema version 7. |
| 1.19 | 2026-12-12 | AMEND-2026-12-12-06: (CHANGE-0016): §2.1 — papers' fields. |
| 1.18 | 2026-12-04 | AMEND-2026-12-04-19: (CHANGE-0013): §2.1 — X articles' fields. |
| 1.17 | 2026-12-04 | AMEND-2026-12-04-16: (CHANGE-0013): the ledger's `kind` and `unit`; schema version 6. |
| 1.16 | 2026-12-04 | AMEND-2026-12-04-14: (CHANGE-0012): §2.2 — the Substack and video steps. |
| 1.15 | 2026-12-04 | AMEND-2026-12-04-07: (CHANGE-0012): `text` stored; schema version 5; retention 365. |
| 1.14 | 2026-12-04 | AMEND-2026-12-04-06: (CHANGE-0012): §2.1 — `text` may come from the feed. |
| 1.13 | 2026-12-04 | AMEND-2026-12-04-03: (CHANGE-0011): `usage_ledger`; schema version 4. |
| 1.12 | 2026-12-03 | AMEND-2026-12-03-08: (CHANGE-0010): §2.2, §5 — the scheduled lifecycle; pruning after scheduled runs. |
| 1.11 | 2026-12-03 | AMEND-2026-12-03-03: (CHANGE-0010): §1, §5, §6 — `collected_articles` and `deliveries`; schema version 3. |
| 1.10 | 2026-12-01 | AMEND-2026-12-01-02: (CHANGE-0009): §2 — asking reads summaries and reasons through `kb_article_texts`. |
| 1.9 | 2026-11-30 | AMEND-2026-11-30-06: (CHANGE-0008): §2.2, the knowledge-base build after delivery. |
| 1.8 | 2026-11-30 | AMEND-2026-11-30-02: (CHANGE-0008): §1, §5, §6 — the `kb_*` tables, exempt from pruning; schema version 2, migrated in place from 1. |
| 1.7 | 2026-11-29 | AMEND-2026-11-29-08: §4 — `category` is a string by design; three values carry meaning (ADR-0022). |
| 1.6 | 2026-11-28 | AMEND-2026-11-28-11 (CHANGE-0007): the lifecycle shows the article-text step. |
| 1.5 | 2026-11-28 | AMEND-2026-11-28-10 (CHANGE-0007): `NewsArticle.text`, in memory only. |
| 1.4 | 2026-11-28 | AMEND-2026-11-28-07 (CHANGE-0006): lifecycle and the dedup invariant cover a source list. |
| 1.3 | 2026-11-28 | AMEND-2026-11-28-03 (CHANGE-0005): article fields as the Hacker News source fills them. |
| 1.2 | 2026-11-27 | AMEND-2026-11-27-08: persisted tables drawn; store stages in the lifecycle; cross-run identity, empty source fields and config validation corrected. |

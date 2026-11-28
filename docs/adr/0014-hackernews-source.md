---
status: 'accepted'
date: 2026-11-28
decision-makers: [akei9]
---

# ADR-0014: Hacker News Source via the Algolia Search API

## Status history

- 2026-11-28 - proposed by @akei9
- 2026-11-28 - accepted by @akei9 (#217)

## Context

Milestone M4 widens what a digest can draw on. Hacker News is its first deliverable: what
technical readers are discussing is a signal the press feeds miss, and the registry (ADR-0010)
was built so a new source is an adapter, not a pipeline change. The scenarios in
`docs/spec/behavior/hackernews.feature` (`@AC-hn-1` … `@AC-hn-6`) were written first and
leave three things to this decision: which API, what makes a story "popular", and the
configuration keys a reader sets — a public contract, which is why it is decided here.

In this deliverable Hacker News is selectable on its own (`"source": "hackernews"`).
Combining it with RSS in one run changes the `source` contract and is M4's next decision.

## Decision Drivers

- Select by recency and popularity, both of which the reader controls (`@AC-hn-1`, `@AC-hn-2`).
- Every article carries a link, including text posts (`@AC-hn-3`, C12).
- The model gets more than a headline (`@AC-hn-4`).
- A failure is logged and ends the run like an empty fetch, never a crash (`@AC-hn-5`).
- A run cannot hang on an unresponsive API (NFR-001).
- No credentials, no new dependency.

## Considered Options

1. **The official Firebase API** (`hacker-news.firebaseio.com/v0`). Authoritative, but
   `topstories` returns up to 500 ids and each story is another request, with no filtering
   by time or points on the server. A run would make hundreds of requests to select tens of
   stories. *Rejected.*

2. **An RSS bridge such as hnrss.org, through the existing RSS adapter.** No new code: a
   feed URL in `feed_path`. But it depends on an unaffiliated volunteer service, the
   threshold lives in a URL query string that `check` cannot validate, and it gives no
   typed points or comment counts. It stays possible for anyone who prefers it. *Rejected
   as the built-in.*

3. **The Algolia HN Search API** (`hn.algolia.com/api/v1/search`), operated for Y
   Combinator. One unauthenticated request filters by creation time and points on the server
   and returns title, URL, points, comment count, creation time and a text post's text.
   *Chosen.*

## Decision

A built-in source adapter registered as **`hackernews`**, issuing one request per run:

```
GET https://hn.algolia.com/api/v1/search
    ?tags=story
    &numericFilters=created_at_i>{now - hours_back},points>={hn_min_points}
    &hitsPerPage={hn_max_stories}
```

**Configuration.** Two new top-level keys, flat like `feed_path` and `retention_days`, and
inert unless the Hacker News source is selected:

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `hn_min_points` | integer ≥ 0 | `100` | A story needs at least this many points |
| `hn_max_stories` | integer 1–1000 | `30` | At most this many stories are fetched (1000 is the API's page limit) |

The time window is the existing `hours_back`, so "recent" means the same for every source.

**Selection order.** Stories are ordered by points, highest first, before the cap applies.

**Mapping to `NewsArticle`.**

| Field | Value |
| --- | --- |
| `title` | The story title |
| `link` | The story's URL; for a text post without one, its discussion page `https://news.ycombinator.com/item?id={id}` |
| `description` | `"{points} points and {comments} comments on Hacker News."`, followed by a text post's own text, HTML stripped, capped at 500 characters like RSS |
| `published` | The story's creation time, ISO 8601 |
| `source` | `"Hacker News"` |
| `region` | `"Global"` |

Stories sharing a URL are deduplicated within the fetch; across runs the article store
already excludes anything delivered (§4.3).

**Failure.** A network error, timeout, HTTP error status or malformed response is logged at
ERROR naming Hacker News, and the adapter returns no articles; the pipeline then ends as it
does for an empty fetch, with exit status 1. **Bounds** match the feed downloads: every
socket operation times out after 10 seconds, and the request is abandoned after 30 seconds
overall.

## Consequences

### Positive

- A second built-in source, selected by name, with no change to `pipeline.py`.
- One request per run, filtered on the server.
- The popularity threshold is validated by `check`, like every other key.

### Negative

- **Scoring a Hacker News story is thin.** Most stories are a link and a headline; the model
  sees the title, points and comment count, not the article. M4's full-article text
  deliverable is what deepens this, for every source.
- Two keys that matter only for one source sit at the top level of the configuration.
  Acceptable at two; if per-source settings multiply, the combining-sources decision is the
  place to group them.
- A dependency on Algolia's service. It has run since 2014 and is linked from Hacker News
  itself; if it went away the adapter fails per `@AC-hn-5`, and option 1 remains a fallback.

### Neutral

- Region is fixed as `"Global"`. Slack shows its default 🌐 for an unknown region; no
  renderer changes.
- `hn_min_points` and `hn_max_stories` are ignored when another source is selected, as
  `feed_path` is when this one is.

## Compliance

- [ ] `docs/spec/technical-spec.md` §2.2, §2.3 and `api-contracts.md` §2 describe the adapter
      and its keys
- [ ] Enforcement mechanism: tests for the request's filters, ordering, the cap, both link
      forms, the description, deduplication, each failure mode and the deadline, and schema
      tests for both keys — all without network access
- [x] `docs/adr/README.md` registry row added
- [ ] `config.example.json` and the configuration reference document both keys
- [ ] The custom-source guide no longer presents Hacker News as an adapter to write yourself

## References

- Acceptance scenarios: `docs/spec/behavior/hackernews.feature` (`@AC-hn-1` … `@AC-hn-6`),
  authored before this decision
- Milestone M4; #213, #214
- [ADR-0010](0010-plugin-registry.md) — the registry the adapter registers with
- [ADR-0011](0011-article-store.md) — cross-run deduplication
- PRD NFR-001 (bounded network calls); constitution C12

---
status: 'accepted'
date: 2026-11-28
decision-makers: [akei9]
---

# ADR-0015: `source` Accepts a List; Sources Are Merged Before Scoring

## Status history

- 2026-11-28 - proposed by @akei9
- 2026-11-28 - accepted by @akei9 (#226)

## Context

Milestone M4's second deliverable: one run draws on several sources, so RSS feeds and Hacker
News (ADR-0014) feed the same digest. Today `source` names exactly one adapter, and
`create_source(config)` returns it. The scenarios in
`docs/spec/behavior/combined-sources.feature` (`@AC-sources-1` … `@AC-sources-6`) were
written first. They leave this decision to fix how the list is configured, where merging
happens, what counts as the same story, and what a failing source does to the run.

The `source` key is a public configuration contract that users keep in files, which is why
this is an ADR and not a task. ADR-0010's registry and the `SourceAdapter` interface are
unchanged.

## Decision Drivers

- Existing configurations, `"source": "rss"` among them, keep working unchanged (`@AC-sources-5`).
- Articles from every source are ranked against each other, not per source (`@AC-sources-1`).
- A story two sources carry appears once (`@AC-sources-2`).
- One failing source does not cost the reader the others (`@AC-sources-3`); all failing still
  fails the run (`@AC-sources-4`).
- A wrong list fails in `check`, before any network call (`@AC-sources-6`).
- Third-party sources combine exactly like built-ins; `pipeline.py` names no adapter.

## Considered Options

1. **`source` also accepts a list.** `"source": "rss"` keeps its meaning; `"source": ["rss",
   "hackernews"]` combines. No new key and no deprecation. The cost is a key whose value is
   either a string or a list. *Chosen.*

2. **A new `sources` list; `source` deprecated.** The cleaner name for a list, but every
   existing configuration would warn until edited, and two keys would describe one thing
   until the old one was removed — the churn ADR-0013 accepted for `user_context` because the
   new shape was richer. Here it would only be plural. *Rejected.*

3. **A list of objects with per-source settings**, e.g. `[{"name": "hackernews",
   "min_points": 200}]`. It would let `hn_*` and `feed_path` move under their source. But it
   is a larger contract change for a need nobody has shown yet: two source-specific keys sit at
   the top level today, and ADR-0014 named this as the place to group them *if they multiply*.
   They have not. *Deferred.*

4. **Merge inside the pipeline.** `pipeline.py` would loop over sources. Rejected: the
   pipeline would learn about multiplicity and failure isolation, which belong next to the
   adapters, and it would no longer hold a single `SourceAdapter`.

## Decision

**Configuration.** `source` is either a non-empty string, as today, or a **non-empty list of
distinct, non-empty strings**, each a registered source name. The default stays `"rss"`.

```json
{ "source": ["rss", "hackernews"] }
```

Validation reports an empty list, a non-string or empty entry, and a repeated name, each
naming the entry (`source[1]`). `check` resolves every listed name against the registry, as
it does for a single name today.

**Composition.** `create_source(config)` returns the single adapter for a string, unchanged.
For a list it returns a **`CombinedSource`**, a `SourceAdapter` built from each named
adapter's `from_env()`, in list order. It is not registered under a name of its own; it is
how a list is served. `pipeline.py` does not change.

**Merging.** `CombinedSource.fetch(config)` calls each source in list order with the same
configuration, then concatenates the results, keeping the first occurrence of a story and
dropping later ones:

- **Same story** means the same `link`, or the same title once lower-cased and stripped of
  surrounding whitespace — the rule RSS already applies within a run. An HN item linking a
  press article that an RSS feed also carries is therefore one story.
- **First-listed wins.** The kept article is the one the earliest-listed source produced, so
  the order in `source` decides whose description and region the model sees.

**Failure isolation.** A source that raises is caught, logged at ERROR naming it, and
contributes nothing; the others still run. A source that fails by returning no articles, as
both built-ins do, simply contributes nothing. If every source contributes nothing, the merged
result is empty and the pipeline ends as it does today for an empty fetch, with exit status 1.

**Ranking** is unchanged: the merged list goes to `filter_and_categorize` as one pool, so
`top_n_stories` and `min_relevance_score` apply across sources. There is no per-source quota.

## Consequences

### Positive

- RSS and Hacker News, and any third-party source, can feed one digest.
- Existing configurations need no edit and log no warning.
- A source going down degrades a combined digest instead of cancelling it.
- Cross-source duplicates are removed before any tokens are spent on them.

### Negative

- **No per-source quota.** A source with many articles can crowd out a smaller one; the
  ranking is purely by score. A quota is easy to add later if a real config needs it.
- **A partially failed run exits 0.** As with a single failing RSS feed today, the failure is
  logged, not signalled in the exit status. A scheduled run's logs are where an outage shows.
- **Cost scales with the pool.** Every article from every source is scored; adding Hacker
  News to the bundled feeds adds up to `hn_max_stories` articles to each run's filter calls.
- `source` has two shapes, which the reference documentation and `check` must make clear.

### Neutral

- Title matching is exact after normalisation, as within RSS today; near-duplicate headlines
  from different outlets are not merged.
- Source-specific keys (`feed_path`, `hn_min_points`, `hn_max_stories`) stay top-level and
  apply to their source wherever it appears in the list.

## Compliance

- [ ] `docs/spec/technical-spec.md` §2.2, §2.3 and `api-contracts.md` §2, §3.4 describe the
      list form, `CombinedSource`, merging and failure isolation
- [ ] Enforcement mechanism: tests for each validation problem, `check` resolving every
      listed name, list-order precedence, link and title deduplication across sources, a
      raising source isolated and logged, every source empty yielding nothing, and the string
      form unchanged
- [x] `docs/adr/README.md` registry row added
- [ ] The configuration reference and `config.example.json` show the list form

## References

- Acceptance scenarios: `docs/spec/behavior/combined-sources.feature` (`@AC-sources-1` …
  `@AC-sources-6`), authored before this decision
- Milestone M4; #213, #224
- [ADR-0010](0010-plugin-registry.md) — the registry each listed name resolves through
- [ADR-0014](0014-hackernews-source.md) — the second built-in source, and the deferred
  grouping of source-specific keys

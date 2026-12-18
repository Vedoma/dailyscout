---
status: 'accepted'
date: 2026-12-17
decision-makers: [akei9]
---

# ADR-0033: Feed Collections — Named, Checked Feed Sets Shipped With the Package

## Status history

- 2026-12-17 - proposed (#533)
- 2026-12-17 - accepted under the owner's delegation of 2026-12-17 ("Don't wait on me with
  anything. I know that your judgment will be good. Let's deliver this."), recorded in
  `docs/product/brief-research-assistant.md` (#533)

## Context

The RSS source reads one feed file: the bundled `feeds/default.json` (24 tech and business
feeds in three regions), or the reader's own file through `feed_path`. A reader following
veterinary medicine or AI in healthcare and its regulation must find every feed, check that
it works with Daily Scout, and keep it working. The brief
(`docs/product/brief-research-assistant.md`, outcome 5) asks for checked sources for those
fields. The scenarios in `docs/spec/behavior/feed-collections.feature` (`@AC-feeds-1` …
`@AC-feeds-5`) were written first.

Research papers solved the same problem with a shipped catalog chosen by id (ADR-0030).
Feeds are simpler: no catalog query, only a list of addresses per region.

## Decision Drivers

- A reader who changes nothing reads exactly what they read today.
- A reader's own feed file keeps working, alone or with collections.
- Collections use the feed-file format the reader already knows.
- A collection's feeds are checked when it ships, and that check is recorded.

## Considered Options

1. *Document feed URLs in a guide and let readers copy them into their own file.* Every
   reader repeats the work, and fixes never reach them. *Rejected.*
2. *Add the new feeds to `default.json`.* Every reader of tech news would start reading
   veterinary journals. *Rejected.*
3. *Named collections in the package, chosen by a list setting, combined with `feed_path`.*
   *Chosen.*

## Decision

### The setting

`feed_collections` is a list of collection names. Each name is a file
`feeds/collections/<name>.json` in the package, in the feed-file format: an object mapping
a region key to a list of `{name, url, description}`.

| `feed_collections` | `feed_path` | Feeds read |
| --- | --- | --- |
| absent | absent | `default.json`, as today |
| absent | set | the reader's file, as today |
| set | absent | the named collections |
| set | set | the named collections and the reader's file |

`default` is also a collection name, so a reader can keep today's feeds and add others:
`["default", "veterinary"]` (`@AC-feeds-1`, `-2`, `-3`).

Feeds are merged by region in the order given. A URL that appears more than once is read
once, under its first region (`@AC-feeds-1`). The RSS source's de-duplication of articles by
link and title is unchanged.

`dailyscout check` rejects an unknown name, a name given twice, and an empty list, naming the
collections that exist (`@AC-feeds-4`). `feed_collections` is read only by the `rss`
source, as `feed_path` is.

### The collections shipped

The first three, for the research-assistant brief:

| Name | For | Region keys |
| --- | --- | --- |
| `health-ai` | AI and digital health in healthcare | `EMEA`, `US/NORAM`, `APAC`, `Global` |
| `health-regulation` | Regulators and policy for medicines, medical devices, health data and AI | as available |
| `veterinary` | Veterinary medicine and companion-animal health | as available |

Each feed in a collection was fetched with feedparser's own User-Agent, returned valid RSS
or Atom, carried items dated within the 14 days before the check, and carried links. The
feeds' guide records, per collection, the date checked and what each feed's items carry. A
feed that refuses automated readers is left out, never worked around.

A region key is free text, as in the reader's own feed file. `Global` is used for
international bodies.

### Checked in the package

A test loads every collection and requires at least one region, and, for every feed, a
non-empty name and description and an `https` address (`@AC-feeds-5`). Collections are
package data, so the wheel, the sdist and the container image carry them.

## Consequences

### Positive

- A reader of a new field starts from checked feeds, by name, and receives fixes with each
  release.
- No new source, adapter or dependency: the RSS source reads more files.

### Negative

- **Bundled feeds rot.** Publishers move or close feeds; a dead feed is logged and skipped,
  as any feed is, until a release fixes it.
- **The collections are a curation the project owns.** Each new one adds upkeep.

### Neutral

- Collections say nothing about relevance: scoring against the reader's profile still
  decides what reaches the digest and the knowledge base.

## Compliance

- [ ] api-contracts §2: `feed_collections` and the collection names.
- [ ] technical-spec: the RSS source reads collections.
- [ ] Enforcement mechanism:
  - a test for each `@AC-feeds-` scenario;
  - the well-formedness test over every shipped collection;
  - a test that each collection is read through package resources, as `default.json` is.
- [ ] `docs/adr/README.md` registry row added

## References

- Brief: `docs/product/brief-research-assistant.md`
- Acceptance scenarios: `docs/spec/behavior/feed-collections.feature`
- [ADR-0030](0030-research-papers.md): a shipped catalog chosen by id

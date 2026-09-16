# Spec delta - CHANGE-0002

## ADDED - §4.3 Article store

Daily Scout persists what it has delivered. The store is a single SQLite file behind an
`ArticleStore` interface (ADR-0011), created on first use with no setup step, and registered
through the ADR-0010 registry so an alternative backend can be supplied without forking.

Recorded per run: the run itself, and each **delivered** article with its score, category and
summary. Articles that were fetched but not delivered are not recorded as seen, so a failed
delivery does not silently lose stories.

Retention defaults to **90 days** and is configurable. Pruning runs automatically after a
successful run; a pruning failure is logged and does not fail the run.

A store that cannot be opened or written **fails the run**, naming the store. Continuing
statelessly would re-deliver everything and present as a deduplication bug.

Concurrent runs against one store are not supported. This is a scheduled single-tenant tool.

## MODIFIED - §2.3 Source adapter

**Before:** Dedup sets are **per-invocation only**. A failing feed is caught per-feed and
logged at WARNING, so one bad feed cannot abort a run — but an error mid-loop abandons that
feed's remaining entries. No network timeout is set.

**After:** Within a run, articles are deduplicated by URL and normalised title as before.
Across runs, an article already delivered is excluded using the article store (§4.3), so
overlapping windows no longer re-deliver the same story. A failing feed is caught per-feed and
logged at WARNING, so one bad feed cannot abort a run — but an error mid-loop abandons that
feed's remaining entries. No network timeout is set.

## MODIFIED - §4.1 Entity Overview

**Before:** One entity, `NewsArticle` — a plain mutable dataclass. There is **no
persistence**: no database, no cache, no file store.

**After:** `NewsArticle` remains the single currency passed between stages. It is now also
**durable**: delivered articles are persisted with the run that delivered them (§4.3). The
entity's shape is unchanged — persistence records it rather than replacing it.

## MODIFIED - §4.2 Key Invariants, item 5

**Before:** Deduplication guarantees hold **within one invocation only**. Two runs over
overlapping windows will re-deliver the same article.

**After:** Deduplication holds **within a run and across runs**, for as long as the retention
bound keeps the earlier delivery on record. Beyond the bound an article may recur; retention
is therefore a deliberate trade between store size and duplicate suppression.

## MODIFIED - api-contracts §2 Configuration Schema

**Before:** the table has no key for storage.

**After:** adds `store_path` (string, default: a platform-appropriate user data directory)
and `retention_days` (int, default `90`, minimum `1`).

## REMOVED - data-model §5, §6

The sections stating that soft deletion and migration are "not applicable — nothing is
stored" are removed. §5 becomes the retention policy; §6 records that a schema version is
written from the first release and that no migration path is required until a second schema
version exists.

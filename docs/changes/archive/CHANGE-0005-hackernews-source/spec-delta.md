# Spec delta - CHANGE-0005

## MODIFIED - §2.3 Source adapters

**Before:** `RSSSource` is the only source implementation shipped, registered as `rss`.

**After:** two built-in sources ship — `rss` and `hackernews` (ADR-0014). The Hacker News
adapter makes one request to the Algolia HN Search API for stories created within
`hours_back` with at least `hn_min_points` points, orders them by points and keeps at most
`hn_max_stories`. Each story becomes an article whose link is the story's URL, or its
discussion page for a text post; whose description states its points and comments, followed
by a text post's own text, capped at 500 characters; whose source is `"Hacker News"` and
region `"Global"`. Stories sharing a URL are deduplicated within the fetch. A failure is
logged at ERROR and yields no articles, so the run ends as for an empty fetch. Socket
operations time out after 10 seconds and the request is abandoned after 30.

## MODIFIED - §2.2 Configuration

**Before:** the defaults table and schema have no source-specific keys besides `feed_path`.

**After:** adds `hn_min_points` (int ≥ 0, default 100) and `hn_max_stories` (int 1–1000,
default 30), inert unless `source` is `hackernews`.

## MODIFIED - api-contracts §2 Configuration Schema

**Before:** no Hacker News keys.

**After:** documents `hn_min_points` and `hn_max_stories`, and lists `hackernews` among the
built-in `source` names.

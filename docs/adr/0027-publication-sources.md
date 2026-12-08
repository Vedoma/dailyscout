---
status: 'accepted'
date: 2026-12-03
decision-makers: [akei9]
---

# ADR-0027: Substack, YouTube and Blogs — Feeds First, Text Kept, Videos Watched on Request

## Status history

- 2026-12-03 - proposed by @akei9
- 2026-12-03 - accepted by @akei9 (#328)

## Context

The accepted brief `docs/product/brief-social-sources.md` puts Substack and YouTube first,
then X, and asks that blogs are covered as well (answer 6). Its answers settle the depth of
each source:

- **YouTube (answer 2):** a video's title and description by default. Optionally, a Gemini
  model watches it, bounded per run.
- **Substack (answer 3):** the free preview by default. With the reader's own login, paid
  posts are read in full.
- **Text (answer 5):** kept for one year.

The scenarios in `docs/spec/behavior/publication-sources.feature` (`@AC-pub-1` …
`@AC-pub-11`) were written first.

What exists already:

- **Feeds.** The RSS source (`RSSSource`) reads any RSS or Atom feed through `feedparser`.
  Every Substack publication publishes one at `/feed`, and every YouTube channel at
  `https://www.youtube.com/feeds/videos.xml?channel_id=…`. Most blogs publish one too.
  So all three can be read today, but only as a 500-character description: the feed's
  own content is ignored.
- **Article text (ADR-0017).** It fetches an article's page after scoring, honouring
  `robots.txt`, and summarises from its text. It never stores the text.
- **What the official APIs allow.** YouTube's official API does not give transcripts of
  other people's videos. The Gemini API accepts a public YouTube address as video input.
  Substack has no public API.

## Decision Drivers

- Every access stays inside what the platform offers: feeds, an official API, or the
  reader's own subscription. Nothing scrapes (brief, property 4).
- Video analysis costs model tokens for every minute watched, so it must be opt-in and
  bounded.
- The reader's Substack login is a credential, and must reach Substack and nothing else.
- The feed format, `{name, url, description}` per region, is a public contract
  (ADR-0018). It should not need to change.

## Considered Options

- **Separate source adapters for Substack and YouTube**, each with its own configuration.
  Rejected: both are feeds, and splitting them would duplicate the RSS source and its
  deadline, deduplication and window logic.
- **Recognising them inside the RSS source** (chosen). A feed's kind follows from its
  address; what differs is what happens to the article after scoring.
- **Fetching YouTube transcripts with an unofficial library.** Rejected: it is outside
  YouTube's terms, and is blocked from cloud addresses.

## Decision

### Every feed's own text is read

The RSS source keeps an entry's content (`content:encoded`, or Atom `content`) as the
article's `text`. It is converted to plain text and capped at `article_text_max_chars`.
The description stays the 500-character teaser used for scoring.

- **Summaries:** summarising already prefers `text` (ADR-0017), so a Substack post or a
  blog's full post is summarised from what the feed carries (`@AC-pub-1`).
- **`fetch_article_text`** now fetches pages only for articles that have no text yet.

### Substack

A Substack article is one whose link is on a `*.substack.com` host. A publication on its
own domain is read from its feed alone, as a blog is.

- **Without a login,** a paid post is scored and summarised from the preview its feed
  carries (`@AC-pub-2`).
- **With `SUBSTACK_SID` set** in the environment, holding the value of the reader's own
  `substack.sid` cookie: after scoring, each Substack article is fetched with that cookie
  by the article-text fetcher (ADR-0017), which honours `robots.txt`. Its text replaces
  the preview (`@AC-pub-3`).
- **The cookie goes to `https://*.substack.com` only.** The host is checked again on every
  request and on every redirect, and a redirect elsewhere is refused. The value is never
  logged.
- **The `fulltext` extra** is required, as for `fetch_article_text`. A configured login
  without it fails before fetching.

### YouTube

A YouTube article is one whose link is a `youtube.com/watch` or `youtu.be` address. By
default it is read from its feed: title, description and link (`@AC-pub-4`).

With video analysis on:

| Key | Values | Default |
| --- | --- | --- |
| `youtube_video_analysis` | `true` / `false` | `false` |
| `youtube_video_model` | a Gemini model name; required when analysis is on | — |
| `youtube_max_videos_per_run` | integer ≥ 1 | `3` |

1. **Choosing videos:** after scoring, the highest-scored videos up to the bound are
   chosen. Ties go in fetch order (`@AC-pub-6`).
2. **Watching:** for each, the Gemini model is given the video's address and asked for a
   plain-text account of what the video says: its claims, the names, the numbers. The
   account is capped at `article_text_max_chars` and becomes the video's `text`
   (`@AC-pub-5`).
3. **Cost:** low media resolution is requested to bound tokens per minute. Usage is
   recorded under the video model like any other model's (ADR-0020, ADR-0026).
4. **Failure:** a failed or refused call leaves the video with its description, and the
   run continues (`@AC-pub-7`).

The interface is a non-abstract `LLMAdapter.describe_video(url, config) -> str | None`,
implemented by the Gemini adapter. A video adapter is created from the Gemini registry
entry, whatever `llm_provider` is. Analysis therefore needs `GOOGLE_API_KEY` and the
`gemini` extra, and `dailyscout check` says so.

There is no default model, because model names change faster than releases. The setup
guide tells the reader's agent to choose a current Gemini model.

Like any article text, the account is untrusted third-party content (ADR-0019). A video
can carry instructions too, so the prompt frames the video as data, and the summariser
frames its account the same way.

### Blogs: `dailyscout discover URL`

```
dailyscout discover URL
```

1. **Fetching:** one GET, bounded by the feed timeouts, with Daily Scout's user agent.
2. **Finding the feed:** the page's `<link rel="alternate">` feeds (RSS or Atom), in page
   order. A YouTube `/channel/UC…` address maps to its feed without any fetch.
3. **Output:** the feed entries to add to the feed file, as JSON, on stdout. Nothing is
   written (`@AC-pub-8`).
4. **No feed:** it says so and exits 1 (`@AC-pub-9`). YouTube can show a consent page
   instead of the channel to a request from the EU. In that case the message asks for the
   channel's `/channel/UC…` address.

### Text is kept, for one year by default

- **Stored text.** Delivered and collected articles store their `text`, capped at
  `article_text_max_chars`. This supersedes ADR-0017's "never stored": the brief asks for
  the full version of each item, and posts are short.
- **Retention.** `retention_days` now defaults to 365 (answer 5). A configuration that
  sets it keeps its value.
- **Reading it back.** `dailyscout report --with-text` shows each article's stored text
  below its summary, escaped as plain text, and still links the original (`@AC-pub-10`,
  `@AC-pub-11`).

## Consequences

### Positive

- Substack, YouTube and nearly every blog work through the feed file that exists now,
  with no new source adapter.
- Summaries improve for every feed that carries its posts in full, with no extra request.
- The reader can read an item's text later without opening the platform.

### Negative

- **Summaries cost more** for feeds that carry full posts: up to `article_text_max_chars`
  more input per summarised article.
- **Video analysis is expensive** per minute of video, so the bound matters. It depends on
  the Gemini API accepting YouTube addresses, a feature Google can change.
- **Paid posts on custom domains** are read as previews only.
- **The store grows.** A year of capped text is kept, about 4 KB per article by default.
- **Using the Substack cookie** relies on the reader's own subscription and Substack's
  pages; Substack can change how its pages are served.

### Neutral

- The X API is a separate source with its own costs and limits: ADR-0028.

## Compliance

- [ ] api-contracts:
  - §1: `discover` and `report --with-text`;
  - §2: the three YouTube keys, and the new `retention_days` default;
  - §3.2: `describe_video`;
  - the environment table: `SUBSTACK_SID`.
- [ ] data-model: the stored `text`.
- [ ] technical-spec:
  - the source section: feed text, Substack and YouTube;
  - §5: the cookie's host rule, and video accounts as untrusted.
- [ ] ADR-0017's status history records that its storage clause is superseded.
- [ ] Enforcement mechanism:
  - a test for each `@AC-pub-` scenario, offline, with recorded Substack, YouTube and blog
    feeds and pages;
  - a test that the cookie is never sent to another host, including through a redirect;
  - a test that no video is watched when analysis is off.
- [ ] `docs/adr/README.md` registry row added

## References

- `docs/product/brief-social-sources.md`: properties 2 and 4, outcomes 3 and 5, answers 2,
  3, 5 and 6
- Acceptance scenarios: `docs/spec/behavior/publication-sources.feature`
- [ADR-0017](0017-article-text.md): article text, whose storage clause this supersedes
- [ADR-0019](0019-untrusted-source-content.md): untrusted content
- [Gemini API: video understanding](https://ai.google.dev/gemini-api/docs/video-understanding)
- [YouTube Data API: captions.download](https://developers.google.com/youtube/v3/docs/captions/download)
  (owner-only)

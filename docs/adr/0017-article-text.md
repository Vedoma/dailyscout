---
status: 'accepted'
date: 2026-11-28
decision-makers: [akei9]
---

# ADR-0017: Optional Article Text for Summaries, Fetched After Scoring

## Status history

- 2026-11-28 - proposed by @akei9
- 2026-11-28 - accepted by @akei9 (#237)
- 2026-12-04 - its "never stored" clause superseded by ADR-0027: article text is kept with
  the article

## Context

The model scores and summarises each article from its source's description: an RSS item's
teaser, or a Hacker News story's points and comment count (technical-spec §2.4). Summaries can
therefore only restate a teaser, and an HN item is summarised from little more than a
headline. §2.4 records this as an accepted limitation and names fetching the article as the
way to lift it — at the cost of network calls, politeness decisions, tokens and latency. M4's
last deliverable does that. The scenarios in `docs/spec/behavior/article-text.feature`
(`@AC-fulltext-1` … `@AC-fulltext-6`) were written first.

Four things need deciding: which articles are fetched and when; how text is extracted; how
the tool behaves towards the sites it reads; and the configuration.

## Decision Drivers

- Cost stays bounded and predictable (`@AC-fulltext-2`); nothing changes unless enabled
  (`@AC-fulltext-3`).
- A page that cannot or may not be read never fails the run (`@AC-fulltext-4`, `@AC-fulltext-5`).
- No run hangs on a slow site (NFR-001).
- Installing the core package stays light; a missing component is reported before any work
  (`@AC-fulltext-6`, NFR-004).
- Article text is untrusted input, like feed content (§5).

## Considered Options

**Which articles.**

1. *Every fetched article, before scoring.* Scoring would see substance too, but a default run
   holds hundreds of candidates: hundreds of page loads, most for articles that are then
   discarded, and every filter batch many times larger. *Rejected.*
2. *Only the articles that survived scoring, before summarising.* At most `top_n_stories`
   page loads (10 by default). Scoring stays on the teaser. *Chosen.*

**Extraction.**

1. *A hand-written parser over `html.parser`.* No dependency, but boilerplate removal
   (navigation, cookie banners, related links) is exactly what it would do badly. *Rejected.*
2. *readability-lxml* (Apache-2.0). Light, but tuned for browser reader views and weaker on
   news layouts. *Rejected.*
3. *trafilatura* (Apache-2.0), purpose-built for article text and used here only as a parser:
   it is handed HTML this project fetched, and never fetches anything itself. *Chosen*, as an
   optional extra.

## Decision

**Configuration.** Two new top-level keys:

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `fetch_article_text` | boolean | `false` | Read each selected article's page before summarising |
| `article_text_max_chars` | integer 500–20000 | `4000` | Longest article text given to the model, per article |

**When.** After `filter_and_categorize`, before `generate_summaries`, for the articles that
survived — at most `top_n_stories` — one after another. Articles already delivered never
reach this point, and in a `--dry-run`, which stops after filtering, nothing is fetched.

**What the model sees.** `NewsArticle` gains an in-memory `text` field (default `None`, not
stored). When it is set, the summarising prompt gives the model the article's text, capped at
`article_text_max_chars`, in addition to the title, source and description. Scoring prompts
and delivery payloads are unchanged. A summary the model omits still falls back to the
description (§2.4), never to the fetched text.

**Politeness.**

- `robots.txt` is fetched once per host per run, with the same bounds as a page, and the page
  is read only when it allows the user agent `dailyscout`. A `robots.txt` that cannot be read
  counts as allowing, the convention `urllib.robotparser` follows.
- One request per article, sequential, identified as `dailyscout/<version>`.
- Every socket operation times out after 10 seconds and each page is abandoned after 30, the
  bounds feeds use (NFR-001). With the default `top_n_stories` this bounds the step at about
  five minutes in the worst case; in practice it is seconds.
- Only `text/html` responses are parsed; responses larger than 2 MB are not.

**Failure.** A page that errors, times out, is disallowed, is not HTML, is too large or yields
no text leaves `text` unset, so that article is summarised from its description. Each such
page is logged at INFO with the reason, and a summary line at INFO counts how many articles
got their text. Nothing here fails the run.

**Dependency.** `trafilatura` is an optional extra, `dailyscout[fulltext]`. When
`fetch_article_text` is true and it is not installed, `dailyscout check` reports it as a
problem naming the extra, and `run` refuses before any source is fetched — the handling the
optional LLM SDKs already have.

**Untrusted input.** Article text reaches the summarising prompt exactly as feed text does;
§5's open prompt-injection question covers it, and this ADR does not widen the rendered
output, which still carries only the model's summary.

## Consequences

### Positive

- Summaries can draw on what the article says; HN items get substance beyond the headline.
- Cost is bounded by `top_n_stories`: about ten page loads and a few thousand tokens per
  article for the summarising call.
- The core install is unchanged.

### Negative

- **Scoring is unchanged.** Relevance is still judged on the teaser, so an article whose
  teaser undersells it is still dropped before its text is read.
- Summarising prompts grow, by up to `top_n_stories × article_text_max_chars` characters.
- Paywalled pages yield little or nothing and fall back to the teaser.
- The optional extra brings `lxml` and several small packages.

### Neutral

- The fetched text is not stored; reports and later runs never see it. Storing it would be a
  store-schema change for a later decision.

## Compliance

- [ ] `docs/spec/technical-spec.md` §2.2, §2.4 and §6, `api-contracts.md` §2 and
      `data-model.md` describe the keys, the step, the `text` field and its bounds
- [ ] Enforcement mechanism: tests that nothing is fetched when disabled or in a dry run, only
      survivors are fetched, the text reaches the summarising prompt capped, each failure kind
      and a disallowing `robots.txt` fall back to the description, the missing extra fails
      `check` and `run` before fetching, and the deadline bounds a stalled page — all without
      network access
- [x] `docs/adr/README.md` registry row added
- [ ] `pyproject.toml` declares the `fulltext` extra; the configuration reference documents
      both keys and the extra

## References

- Acceptance scenarios: `docs/spec/behavior/article-text.feature` (`@AC-fulltext-1` …
  `@AC-fulltext-6`), authored before this decision
- Milestone M4; #213, #235
- technical-spec §2.4 (the accepted limitation this lifts), §5 (untrusted content)
- PRD NFR-001, NFR-004
- [ADR-0014](0014-hackernews-source.md) — the headline-only source this helps most

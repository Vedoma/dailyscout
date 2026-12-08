# CHANGE-0007: Summaries from the article's own text

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-11-28

## Why

Summaries restate the source's description — an RSS teaser, or a Hacker News story's
points and comment count — because the model never sees the article (technical-spec §2.4,
an accepted limitation). Milestone M4's last deliverable lifts that for the articles that
make the digest. ADR-0017 records the decision: fetch after scoring, survivors only,
`robots.txt` respected, teaser fallback, trafilatura as an optional extra.

## Scope

**In scope**

- `fetch_article_text` and `article_text_max_chars`, validated; the `fulltext` extra, whose
  absence `check` and `run` report up front.
- A fetcher that reads each surviving article's page politely and extracts its text, falling
  back to nothing on any failure.
- A pipeline step between filtering and summarising, and a summarising prompt that uses the
  text when present.
- Documentation and CHANGELOG.

**Explicitly not in scope**

- **Article text for scoring.** ADR-0017 keeps scoring on the teaser.
- **Storing the text.** It is in-memory only; no store-schema change.
- **Parallel fetching, caching, or paywall handling.**

## Affected spec sections

- `docs/spec/technical-spec.md` §2.2, §2.4, §6
- `docs/spec/api-contracts.md` §2
- `docs/spec/data-model.md` (`NewsArticle`)
- `docs/plan/backlog.md` — TASK-033 … TASK-036

## Rollout / risk

**Off by default**, so no existing run changes (`@AC-fulltext-3`).

**The risk worth naming** is a run made slow or unreliable by third-party pages. That is why
only survivors are fetched, each page has a 30-second deadline, and every failure falls back
to the teaser rather than failing the run.

**Reversibility.** Setting `fetch_article_text` to false, or leaving it out, restores the
previous behaviour exactly; nothing is stored.

# CHANGE-0012: Substack, YouTube and blogs

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-12-04

## Why

The brief `docs/product/brief-social-sources.md` puts Substack and YouTube first and asks for
blogs too (answer 6), each item's full version kept for a year (answers 3 and 5), and
videos optionally watched by a Gemini model (answer 2). ADR-0027 designs it: all three are
feeds, read through the RSS source with their own text; paid Substack posts with the
reader's login; videos watched on request, bounded; `dailyscout discover` to find a feed.
The scenarios in `docs/spec/behavior/publication-sources.feature` (`@AC-pub-1` …
`@AC-pub-11`) were written first.

## Scope

**In scope**

- Feed content as article text; page fetching only where text is missing.
- Stored text (schema version 5); `retention_days` defaulting to 365; `report --with-text`.
- `SUBSTACK_SID`, sent to `*.substack.com` only.
- `youtube_video_analysis`, `youtube_video_model`, `youtube_max_videos_per_run`;
  `LLMAdapter.describe_video`, implemented by Gemini; watching relevant videos.
- `dailyscout discover URL`.
- Documentation and CHANGELOG.

**Explicitly not in scope**

- **A Substack or YouTube source adapter** separate from RSS.
- **Transcripts** through YouTube's API or unofficial libraries.
- **Paid posts on custom domains.**
- **Writing to the feed file** from `discover`.
- **X**, which is M9 (ADR-0028).

## Affected spec sections

- `docs/spec/technical-spec.md` §2.1, §2.2, §2.3, §2.4, §2.6, §2.7, §4.3, §5
- `docs/spec/api-contracts.md` §1, §2, §3.2, the environment table
- `docs/spec/data-model.md`
- `docs/plan/backlog.md` — TASK-069 … TASK-077

## Rollout / risk

**Mostly additive.** Two defaults change for existing readers, and both are called out in
the changelog: summaries use a feed's own content when it carries one, and history is kept a
year instead of 90 days. The schema moves to version 5 in place.

**The risks worth naming:**
- **A credential leaving its host.** The Substack cookie is checked against the host on
  every request and redirect.
- **A video model's cost.** Analysis is off by default, bounded per run, and its usage is
  costed like any other.

**Reversibility.** Unsetting `SUBSTACK_SID` and turning analysis off restores the defaults;
`retention_days` can be set back to 90.

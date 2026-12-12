# CHANGE-0015: The digest names Daily Scout, not a topic

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-12-10

## Why

Every daily digest is headed *Daily Tech & Business Digest*, and every weekly or monthly one
*Weekly* or *Monthly Tech & Business Digest*, whatever the reader follows. Since CHANGE-0004
the reader describes their own field in a `profile`, so a digest for a port operator or a
hospital buyer is still headed as tech and business news. Daily Scout now describes itself
as *a self-hosted scout for the field you follow* (#412), and the heading should not name a
topic the digest may not cover.

The Slack footer, *🤖 Curated by Daily Scout*, presents the digest as a robot's work, while
the README and docs now present it by what it does: it reads ahead and reports back.

The scenarios in `docs/spec/behavior/digest-wording.feature` (`@AC-wording-1` …
`@AC-wording-3`) were written first.

## Scope

**In scope**

- **The heading.** A daily digest is headed *Daily Scout digest* and the day; a scheduled
  one *Daily Scout weekly digest* or *Daily Scout monthly digest* and its period. This
  changes Slack's header, Teams' first text block, Google Chat's first line, and the
  email's subject, first line and `<h1>`.
- **The daily date** takes the form scheduled digests already use, *10 December 2026*,
  instead of *December 10, 2026*, and Slack separates it with an em dash like the others.
- **The Slack footer** reads *Reported by Daily Scout • 2 stories from 1 region*.
- The configuration reference and the custom-adapter guide quote the new heading;
  CHANGELOG notes the change.

**Explicitly not in scope**

- **The section headings** (*🔧 TECH NEWS*, *💼 BUSINESS NEWS*, *📰 OTHER NEWS*). They name
  the categories the model assigns, so changing them means changing the categorisation in
  the prompt and the data model. That is a change of its own.
- **A configurable heading.** It would be a new configuration key, which needs an ADR.
- **Third-party adapters.** The default `format_period_message` is unchanged.
- **Footers on Teams, Google Chat or email.** Only Slack has one, and only its wording
  changes.

## Affected spec sections

- `docs/spec/technical-spec.md` §2.5 (daily heading; Slack footer), §2.6 (`period_title`)
- `docs/spec/behavior/digest-wording.feature` — new
- `docs/mkdocs/reference/configuration.md`, `docs/mkdocs/guides/custom-delivery-adapter.md`

## Rollout / risk

**Wording only.** ADR-0018 leaves the layout of delivered messages outside the SemVer
contract, so this needs no `**BREAKING:**` entry. No configuration, stored data or
interface changes.

**The risk worth naming** is a reader filtering their inbox or channel on the old email
subject or header text; the CHANGELOG names the old and new wording.

**Reversibility.** The wording lives in two places, the built-in adapters and
`period_title`; reverting the change restores it.

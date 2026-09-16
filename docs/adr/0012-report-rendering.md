---
status: 'accepted'
date: 2026-09-16
decision-makers: [akei9]
---

# ADR-0012: Reports Render to Markdown and Reuse Delivery Transport

## Status history

- 2026-09-16 - proposed by @akei9
- 2026-09-16 - accepted by @akei9 (#152)

## Context

Milestone M2 adds period reports: "what happened over the last 30 days", answered from stored
history rather than by fetching (`@AC-report-1`, `@AC-report-2`). `milestones.md` records that
this decision is required before M2 can be decomposed into tasks, because the answer changes
what the tasks are.

A report is not a longer digest. The digest is a short daily post — Slack Block Kit sections,
a Teams Adaptive Card, a handful of items with a score and a link. A 90-day report covers
potentially hundreds of articles and wants grouping and narrative, which the existing
formatters were not built for and which the chat platforms constrain: Slack caps a message at
50 blocks and truncates long text, so a report of any size cannot be a single Block Kit
message regardless of how it is composed.

The tempting move is to add `format_report()` to `DeliveryAdapter`. That deserves scrutiny
rather than reflex: the ABC is a **shipped public contract**, and ADR-0010 only just made it
implementable by third parties through entry points. Adding an abstract method breaks every
existing implementation, including any written against the registry in the last release.

Constraints:

- Reports must be reproducible (`@AC-report-3`) — the same window over unchanged data gives
  the same output, so rendering must be deterministic.
- Producing a report must not deliver a digest (`@AC-report-7`).
- C9: artifacts stay plain and portable.
- C12: every claim carries its source, exactly as the digest already does.

## Decision Drivers

- Do not break a public interface that third parties can only just implement.
- A report should be readable outside any chat platform — saved, diffed, pasted into a
  document — which a Block Kit payload is not.
- Grouping and ordering belong to the report, not to each transport, or four adapters
  reimplement the same narrative logic four times.
- Delivery transport (webhook POST, SMTP send) is already solved and should not be duplicated.

## Considered Options

1. **Add `format_report()` to `DeliveryAdapter`.** Symmetric with the digest and reuses the
   adapters directly. *Rejected*: it is a breaking change to a shipped ABC, forces every
   adapter — including third-party ones — to implement long-form rendering, and still runs
   into Slack's block limits. A default implementation would avoid the break but leave four
   adapters each inventing their own narrative structure.

2. **A separate `ReportRenderer` interface, one implementation per platform.** Keeps delivery
   untouched but multiplies the same problem: four renderers, four sets of grouping logic,
   and a new registry for a capability with one shipped implementation. *Rejected as
   premature* — build it if a platform-specific report is ever actually wanted.

3. **Render once to Markdown, then hand the text to the existing transports.** One
   deterministic renderer; adapters keep their current contract; the artifact is readable on
   its own. *Chosen.*

4. **Write the report to a file only.** Simplest, and genuinely useful for a self-hoster, but
   it makes the tool's main new capability unreachable from where teams already read things.
   *Rejected as the primary path*, and retained: stdout is the default sink, so redirecting to
   a file works without a feature.

## Decision

**A report is rendered once, to Markdown, by a renderer that is not a delivery adapter.**

The renderer takes the articles a window query returns and produces a single Markdown
document: a period header, a grouping, and per-article entries carrying title, source, score
and **link** — C12 applies to a report exactly as it does to a digest.

Rendering is **pure and deterministic**: same articles in, same text out, with ordering fixed
by the store query rather than by dictionary iteration or wall-clock time. This is what makes
`@AC-report-3` testable rather than aspirational.

**The `DeliveryAdapter` ABC is unchanged.** No method is added, nothing existing is modified,
and no third-party implementation breaks. Reports reach a destination through the transport
the adapters already expose; where a platform cannot sensibly carry a long document, that is a
delivery-time concern and not a reason to reshape the interface.

**The default sink is stdout.** `dailyscout report` prints Markdown, so the capability is
useful with no configuration, pipes into a file or a pager, and is inspectable in CI. Sending
a report to a chat platform is deliberately *not* part of this decision — it is a follow-on
choice, and making stdout the default keeps M2 from silently becoming a delivery feature
(`@AC-report-7`).

**Markdown specifically**, over HTML or a platform payload: it is plain text that stays
readable unrendered (C6, C9), Slack/Teams/GitHub all render a useful subset, and it diffs —
which matters for a document a reader may compare month to month.

## Consequences

### Positive

- No breaking change: the ABC third parties implement stays exactly as ADR-0010 left it.
- One renderer, so grouping and ordering are defined once and tested once.
- The artifact is useful outside any platform — saved, diffed, version-controlled.
- Determinism is straightforward to test, so `@AC-report-3` is a real check.
- Reports are inspectable in CI without a webhook, which digests never were.

### Negative

- **A report is plainer than a digest.** No Block Kit formatting, no Adaptive Card. That is a
  real loss in polish, accepted because a report is a document rather than a notification.
- **Sending a report to a chat platform is left undecided.** Users may want it, and they will
  have to pipe it themselves until a later change addresses it. Stated plainly rather than
  implied as unnecessary.
- A second rendering path exists alongside the delivery formatters, so "how is output
  produced" now has two answers. The split is along a real seam — notification versus
  document — but it is still two things to learn.

### Neutral

- If a platform-specific report is ever genuinely wanted, option 2 remains available; this
  decision does not foreclose it.
- The window query `delivered_between` already exists (ADR-0011), specified when the store
  was built precisely so this milestone would not reshape the read path.

## Compliance

- [ ] `docs/spec/technical-spec.md` gains a report section describing the renderer and the
      stdout default
- [ ] Enforcement mechanism: a determinism test rendering the same articles twice and
      asserting byte-equal output; a test asserting no delivery adapter is constructed during
      a report; snapshot coverage of the rendered Markdown
- [x] `docs/adr/README.md` registry row added
- [ ] `DeliveryAdapter` is asserted unchanged — the existing adapter contract tests must pass
      untouched
- [ ] Every article in a rendered report carries its source link (C12)

## References

- Acceptance scenarios: `docs/spec/behavior/period-report.feature` (`@AC-report-1` …
  `@AC-report-9`), authored before this decision so it could not redefine the goal
- Builds on [ADR-0011](0011-article-store.md) (`delivered_between`) and
  [ADR-0010](0010-plugin-registry.md) (the adapter contract this leaves intact)
- [ADR-0004](0004-delivery-adapter-pattern.md) — the delivery pattern, unaffected
- PRD US-007; milestone M2
- Constitution C6 (legible output), C9 (portability), C12 (claims carry sources)

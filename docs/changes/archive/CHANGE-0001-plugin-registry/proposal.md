# CHANGE-0001: Plugin registry replaces hard-coded adapter dispatch

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-09-09

## Why

The living spec records that adapter selection is three hard-coded `if/elif` chains in
`pipeline.py` (§2.4, §2.5, §3.4). Three consequences follow, all documented rather than
speculative:

1. **A third party cannot add an adapter without editing core** (`api-contracts.md` §3.4).
   Subclassing the ABC is necessary but not sufficient — `pipeline.py` must also learn the
   name. That contradicts constitution C11, under which this repository's job is to define
   extension points.
2. **Unknown names fail silently.** An unrecognised `llm_provider` falls through to Claude and
   an unrecognised `delivery_platform` to Slack, so a typo produces a working-looking run
   against the wrong target (§2.4, §2.5).
3. **Source adapters cannot be selected at all.** `pipeline.py` constructs `RSSSource()`
   directly; there is no factory and no config key (§2.3).

ADR-0010 is accepted and records the design, including the constraint that made ADR-0002
unimplementable: adapter imports are deferred per branch so an optional SDK is only imported
when selected, which rules out an eager decorator registry.

This is milestone M0 in `docs/plan/milestones.md` and the oldest open work in the tracker
(#62–#65).

## Scope

**In scope**

- A registry with lazy built-in registration and entry-point discovery for third parties.
- `create_llm`, `create_delivery` and `create_source` replacing the three `_build_*`
  functions and the direct `RSSSource()` construction.
- A `source` configuration key, defaulting to `rss`.
- Unknown adapter names raising an error that lists the registered names.
- Credential checks moving from `pipeline.py` into the adapters that need them.

**Explicitly not in scope**

- **No new first-party adapter.** The registry is the deliverable; which adapter follows is
  left to demand (PRD §3.1). Adding HackerNews here would be spec overreach (C2).
- **No ABC signature change.** ADR-0010 abandons ADR-0002's alternative method names in
  favour of the shipped contract.
- **No configuration typing or validation.** That is TASK-006/007 and a separate change —
  independent of this one, and grouping them would make both harder to review.
- **No change to any rendered delivery payload.** The snapshots must not need regenerating.

## Affected spec sections

- `docs/spec/technical-spec.md` §2.3, §2.4, §2.5, §2.6, §9.3
- `docs/spec/api-contracts.md` §2 (configuration schema), §3.4 (registration)
- `docs/plan/backlog.md` — TASK-001 … TASK-005
- `CHANGELOG.md` — the unknown-name behaviour change

## Rollout / risk

**Breaking change.** A configuration that today runs silently on Claude or Slack because of a
typo will now fail. That is the intent — a run against the wrong provider is worse than a
failed one — but it is a behaviour change and needs a clearly worded changelog entry rather
than a quiet ship.

**The regression that would matter most** is importing an optional SDK unconditionally,
which would break every install without extras. ADR-0010's lazy registration exists for
exactly this, and a test must assert that selecting one provider does not import another's
module. This is the risk to watch in review.

**Reversibility.** The change is confined to adapter construction. The pipeline's stages, the
ABCs and every rendered payload are untouched, so reverting is a single revert with no data
or format migration. Delivery snapshots are the tripwire: if they change, the blast radius
was wider than intended.

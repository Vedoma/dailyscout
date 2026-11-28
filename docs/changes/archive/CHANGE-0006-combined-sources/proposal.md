# CHANGE-0006: Several sources in one run

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-11-28

## Why

The living spec selects exactly one source per run (§2.3). With Hacker News shipped
(CHANGE-0005), a reader who wants the press *and* what technical readers are discussing must
choose one. Milestone M4's second deliverable combines them; ADR-0015 records the decision:
`source` also accepts a list, served by a `CombinedSource` that merges before scoring.

## Scope

**In scope**

- `source` as a non-empty list of distinct registered names, validated and resolved by `check`.
- `CombinedSource`: fetch in list order, deduplicate by link and normalised title
  (first-listed wins), isolate a source that raises.
- Documentation: configuration reference, `config.example.json`, CHANGELOG.

**Explicitly not in scope**

- **Per-source quotas** and **per-source settings objects** (ADR-0015, deferred).
- **Near-duplicate detection** beyond exact normalised titles.
- **Reddit.** M4's next deliverable.

## Affected spec sections

- `docs/spec/technical-spec.md` §2.2, §2.3
- `docs/spec/api-contracts.md` §2, §3.4
- `docs/plan/backlog.md` — TASK-029 … TASK-031

## Rollout / risk

**No change for existing configurations.** A string `source` behaves exactly as before
(`@AC-sources-5`), with no warning.

**The risk worth naming** is a combined run that silently loses a source: Hacker News down,
RSS fine, digest delivered, exit 0. ADR-0015 accepts that, consistent with a single failing
feed today, so the failure must be logged at ERROR naming the source (`@AC-sources-3`).

**Reversibility.** Writing `source` back as a string restores single-source runs.

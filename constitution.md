# Daily Scout Constitution

The binding, near-immutable principles that govern how this project is built. Every other
artifact — spec, ADR, design, backlog, code — must not contradict the constitution. It is
**upstream of ADRs**: an ADR may cite the constitution, never the reverse. If a decision
genuinely needs to violate a principle, that is a constitutional amendment (see below),
not an ADR.

This file is **always loaded into an agent's context**: `CLAUDE.md` imports it for Claude
Code, `.cursor/rules/sdd.mdc` for Cursor, `.github/copilot-instructions.md` for Copilot, and
every `.claude/commands/` wrapper loads it before its prompt. But loading is not enforcement
— a principle is only real if a machine or a required review **blocks** a violation. Each
clause below therefore names its enforcement mechanism.

`CLAUDE.md` remains the **operational** authority for this repository (branch strategy,
commit standards, owner checkpoints, the Phase Completion Gate). The constitution is the
**normative** layer beneath it: CLAUDE.md says how work moves, this file says what the work
must satisfy. Where the two appear to conflict, the constitution states the principle and
CLAUDE.md states the procedure — resolve by satisfying both, or amend one of them.

> "Control the ideas, not the code." Under AI-generated code, craftsmanship does not
> disappear — it moves up a level, to the principles, specs, and decisions in this
> repository.

## Principles

The **Status** column states how much of each clause is actually enforced today:

- **`automated`** — a check fails the build on violation.
- **`partial`** — part is checked; the cell says which part, and what carries the rest.
- **`review`** — judgement-based. The PR's review is the gate: on `develop`, the author's,
  recorded in the test outcome it posts before merging; at a release, the owner's
  (`CLAUDE.md` §3).
- **`unenforced`** — **the mechanism named here does not exist yet.** The rule still binds,
  but nothing stops you breaking it.

| # | Principle | Status | Enforcement |
| --- | --- | --- | --- |
| C1 | **The specification is the single source of truth.** No code is written without a corresponding spec entry; no spec entry is left silently un-implemented or un-rejected. | `partial` | `spec-lint`: the documents `sdd.config.yml` resolves to must exist, and each backlog task and PR must carry a *non-empty* Spec Reference (Dependabot's own PRs excepted: they bump a pinned version and cannot carry one). Presence only — the reference is **not** resolved against a real spec section, so a stale `§N` passes |
| C2 | **Spec overreach is a defect.** Implementing more than the spec asks is treated exactly like a bug. | `review` | PR review + the Spec Deviations table in the PR template (undocumented deviation blocks merge) |
| C3 | **Accepted specs are never edited silently.** Changes go through the amendment process in [`SPEC_VERSION.md`](./SPEC_VERSION.md), or as a delta under [`docs/changes/`](./docs/changes/). | `partial` | `spec-lint`: the spec's Revision History, its header and `SPEC_VERSION.md` Current Version must agree; every `CHANGE-NNNN` has a registry row in `docs/changes/README.md` matching its proposal's status, and every row its directory; a Delivered change is archived and cited by a `SPEC_VERSION.md` Changelog row. **That an edit to the spec carries an amendment at all is unchecked** — a spec edit with no version bump passes — and the `<!-- AMENDED -->` markers are review-only, as upstream |
| C4 | **ADRs are immutable once accepted.** Supersede with a new ADR; never edit or delete a settled one. | `partial` | `spec-lint` checks only that every ADR file has a registry row in `docs/adr/README.md`. **Immutability itself is unchecked.** Note ADR-0001..0009 predate this scaffold and use the `NNNN-title.md` form with a `## Status` section; `spec-lint` is adapted to that form precisely because renaming them would breach this clause |
| C5 | **Tests are derived from acceptance criteria,** not from the implementation. | `partial` | `spec-lint`: every task needs >=2 acceptance-criteria checkboxes. That tests *derive from* those criteria rather than from the code is review-only. CI additionally enforces `--cov-fail-under=80` |
| C6 | **User-facing output is legible and accessible.** For this repository that means CLI and digest output: never colour-only signalling, readable without a terminal that supports ANSI, and delivery payloads that degrade to plain text. | `review` | Review. No automated check; the a11y workflow template in the upstream scaffold targets a browser surface this repository does not have |
| C7 | **No secrets in the repository.** Credentials come from the environment. | `partial` | Bandit runs in CI and catches hardcoded-credential patterns (B105/B106); it is not a full secret scanner. GitHub secret scanning with push protection is the complement, and is on — see [`docs/repo-setup.md`](./docs/repo-setup.md) §4 |
| C8 | **Every change is reviewable and reversible.** Atomic PRs; one ADR per PR; changes archived, never deleted. | `partial` | Branch protection per [`docs/repo-setup.md`](./docs/repo-setup.md) — a **settings-level** guarantee, not code — plus the atomic-commit and PR rules in `CLAUDE.md`. Archive hygiene is not checked |
| C9 | **Plain Markdown, zero lock-in.** Artifacts stay portable, self-hostable, tool-agnostic. | `review` | Review; no proprietary/binary artifact format introduced without an ADR. `spec-lint` runs on stock Node with no `package.json` |
| C10 | **Behaviour is specified before it is built.** When a capability has user-facing behaviour, its acceptance scenarios are authored as concrete, human-accepted examples in Phase 3 — *before* the code — and carry stable `@AC-` ids the spec and backlog tasks cite. | `partial` | `spec-lint`: at least one real scenario must exist under `docs/spec/behavior/` carrying an `@AC-` tag, and every `@AC-` a backlog task cites must resolve to a real scenario (dangling citation errors). That scenarios truly precede the code stays review-only |
| C11 | **This repository is the Apache 2.0 core, and only that.** It defines extension points; it does not describe, plan, or contain the proprietary products built on them. Naming an interface a downstream consumer needs is correct; naming that consumer's roadmap, pricing, or feature set is not. | `review` | Review, anchored by [ADR-0001](./docs/adr/0001-apache2-licensing.md). The licensing boundary it records is public and settled; commercial-tier detail belongs in its own repository |
| C12 | **A generated claim carries its source.** Any pipeline output that asserts something about the world links the article or record it came from. Unsourced assertion is a defect, not a formatting preference. | `review` | Review. Delivery snapshot tests pin the presence of source links in rendered output; that every *claim* is grounded is a judgement call |

When you add a principle, you must add its enforcement **and its Status** in the same PR. A
clause whose Status you cannot honestly write is not a principle — it is a wish.

The `unenforced` and `partial` gaps above are recorded deliberately rather than papered
over. Closing them is outstanding work; until then, do not tell yourself the constitution is
enforced.

## Amendment process

The constitution changes rarely and deliberately — a heavier bar than a spec amendment.

1. Open a PR that edits this file and get explicit owner sign-off.
2. Bump the version below (minor for a clarification, major for a changed or removed
   principle).
3. Add a row to the changelog with the rationale.
4. If a principle changes, audit existing ADRs and specs for anything the change now
   contradicts, and open follow-up work for each.

The constitution's amendment log lives **in this file**, not in `SPEC_VERSION.md`: a spec
amendment is routine, a constitutional amendment should be rare and needs owner sign-off.

## Version

**1.3** (unreleased)

### Changelog

| Version | Date | Change |
| --- | --- | --- |
| 1.0 | (unreleased) | Initial constitution, adapted from the [sdd-starter](https://github.com/Vedoma/sdd-starter) scaffold (MIT) for a brownfield repository already at v0.4.0. C1–C10 carried over with Status re-assessed against this repository's actual CI (C5 and C7 are stronger here than upstream; C6 is rescoped from a browser surface to CLI/digest output). C11 (Apache 2.0 core boundary) and C12 (claims carry sources) added as Daily Scout-specific principles. |
| 1.1 | 2026-11-28 | C3 `unenforced` → `partial`: `spec-lint` now checks version-record agreement and the change registry and lifecycle, ported from sdd-starter v0.2.0 (#208). Its `process.mode: sustain` rule — every spec edit must deliver a `CHANGE-NNNN` — was deliberately not adopted while the spec is Draft and fixes amend it directly; revisit on acceptance. No principle text changed. |
| 1.2 | 2026-12-10 | Clarification at the owner's request (#456): the `review` Status names the review that actually gates a merge — the author's on `develop`, recorded with its test outcome, and the owner's at a release — since the per-PR human stop was replaced by owner checkpoints in `CLAUDE.md` §3. C7's Enforcement records that secret scanning and push protection are on (since 2026-12-09). No principle text changed. |
| 1.3 | 2026-12-10 | Clarification (#469): C1's Enforcement records that Dependabot's own PRs skip the PR-body Spec Reference check, which they cannot pass, while the tree is still linted; without it no dependency update, security fixes included, could merge into `develop`. Under the owner's 2026-12-10 instruction to revise rules that block improvements. No principle text changed. |

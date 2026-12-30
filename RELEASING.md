# Releasing Daily Scout

This document orients maintainers to the Daily Scout release process. It is the external-facing summary — the exact command logic lives in `.claude/commands/release.md` and `.claude/commands/phase-review.md`, and the blocking rules live in [`CLAUDE.md` §5](./CLAUDE.md#5-phase-completion-gate-blocking).

## Audience

Project maintainers cutting a new versioned release of Daily Scout.

## Release model

Releases are cut at the end of each **phase** (a bounded batch of planned work tracked via `phase:N-*` GitHub labels). Each release is:

- A semver tag on `main` (e.g. `v0.3.0`)
- Preceded by a merged `develop` → `main` PR
- Preceded by a passing `/phase-review` audit
- Published by its tag: `release.yml` sends the package to PyPI and creates the **GitHub release**, and `docker.yml` pushes the image

The GitHub release starts with a generated list of pull requests. Finish it by hand, as [§Post-merge](#post-merge-tag--backmerge) says.

## Release checklist (quick reference)

Run these three steps in order:

1. **Audit** the phase — `/phase-review <phase-label>` (e.g. `phase:7-testing`). Must report every closed issue as **DELIVERED**.
2. **Cut** the release — `/release <version> <phase-label>` (e.g. `v0.4.0 phase:7-testing`). Opens a draft `develop` → `main` PR with an updated CHANGELOG.
3. **Tag & backmerge** — after the PR merges, run the manual commands in [§Post-merge](#post-merge-tag--backmerge).

## Phase audit gate

`/phase-review` is the **blocking pre-condition** for any release. It cross-checks every closed issue for a phase against the code actually on `develop`:

- **DELIVERED** — merged PR + deliverables verifiable on branch
- **PARTIAL** — merged PR but deliverable is incomplete
- **NOT DELIVERED** — no merged PR found, or deliverables missing

If any issue is PARTIAL or NOT DELIVERED, the gate fails. You must either reopen the issue and fix the gap, or — if the issue is genuinely obsolete — close it with a `won't fix` reason and re-run the audit.

This gate exists because of a 2026-04-13 incident where 5 issues across phases 7–8 were batch-closed as COMPLETED with no corresponding PRs merged, caught only by a retroactive audit. See [`CLAUDE.md` §5](./CLAUDE.md#5-phase-completion-gate-blocking) for the rule.

## Creating a release

`/release <version> <phase-label>` performs (full detail in [`.claude/commands/release.md`](./.claude/commands/release.md)):

1. Runs `/phase-review` — aborts if not clean
2. Verifies `develop` is clean, in sync with origin, and CI is green
3. Prints a summary of the release it is preparing
4. Creates `release/<version>` branch, updates `CHANGELOG.md` with the new version entry (drawn from `git log <prev-tag>..develop`)
5. Opens a draft `develop` → `main` PR
6. Stops at the release checkpoint and hands off to you for the merge

You review the PR, verify the CHANGELOG entries look right, and merge it yourself.

## Post-merge: tag & backmerge

These steps are **not automated** — release tags are high-consequence and should be human-driven. After the `develop` → `main` PR is merged, run:

```bash
# 1. Tag main
git checkout main && git pull
git tag -a <version> -m "Phase N: <description>"
git push origin <version>

# 2. Backmerge main into develop (keeps branches in sync)
git checkout develop && git pull
git merge main
git push origin develop
```

Then finish the GitHub release, once the Release workflow is green:

1. Check that it holds the wheel, the sdist and `dailyscout-<version>.intoto.jsonl`, and that `gh attestation verify <file> --bundle dailyscout-<version>.intoto.jsonl --repo Vedoma/dailyscout` accepts both packages.
2. Put the version's section of `CHANGELOG.md` above the generated notes, with `gh release edit <version> --notes-file <file>`. Write its relative links in full, since they do not work on that page.

## Version scheme

Daily Scout uses [Semantic Versioning](https://semver.org/):

| Change | Bump | Example |
|--------|------|---------|
| End-of-phase release | MINOR | `v0.3.0` → `v0.4.0` |
| Hotfix to `main` | PATCH | `v0.3.0` → `v0.3.1` |
| Breaking change | MAJOR | `v0.x.y` → `v1.0.0` (reserved for post-v1) |

Check the latest tag before proposing a version:

```bash
git tag --list 'v*' --sort=-v:refname | head -1
```

## CHANGELOG format

`CHANGELOG.md` follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Each release gets a dated heading with phase description, and entries grouped under `Added` / `Changed` / `Fixed` / `Removed`. See existing entries in [`CHANGELOG.md`](./CHANGELOG.md) for the style.

`/release` generates the initial draft from `git log <prev-tag>..develop --oneline --no-merges`. You are expected to curate that draft — group related commits, rewrite in user-facing language, drop noise (dependency bumps usually aren't worth a CHANGELOG entry unless they're user-visible).

## Hotfixes

For a hotfix (patch release off `main`):

1. `git checkout -b fix/scope-name main`
2. Fix, commit, PR to `main` (not `develop`)
3. After merge, tag a PATCH version
4. Backmerge `main` → `develop`

Hotfix PRs do **not** go through `/phase-review` — they're scoped to the specific fix, not a full phase.

## Related

- [`CLAUDE.md` §5 Phase Completion Gate](./CLAUDE.md#5-phase-completion-gate-blocking) — the blocking rule
- [`.claude/commands/phase-review.md`](./.claude/commands/phase-review.md) — audit command behavior
- [`.claude/commands/release.md`](./.claude/commands/release.md) — release command behavior
- [`CHANGELOG.md`](./CHANGELOG.md) — release history

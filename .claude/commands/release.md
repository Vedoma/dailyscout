# /release - Cut Phase Release

Codifies the end-of-phase release workflow: verify phase completion, update CHANGELOG, open the `develop` → `main` release PR, then hand off to the user for tag/backmerge.

## Usage

```
/release <version> <phase-label>
```

## Parameters

- **version**: Semantic version tag, e.g. `v0.3.0` (must start with `v`)
- **phase-label**: The GitHub label, e.g. `phase:7-testing` — passed through to `/phase-review`

## Examples

```
/release v0.3.0 phase:7-testing
/release v0.4.0 phase:8-release
```

## Behavior

Execute these steps in order. **Stop immediately** if any step fails.

### Step 1 — BLOCKING: run /phase-review

Invoke `/phase-review <phase-label>`. If the audit reports ANY `PARTIAL` or `NOT DELIVERED` issues, abort with a message pointing the user to the audit output. Do NOT continue.

### Step 2 — Verify branch and working tree

```bash
git status --porcelain          # must be empty
git rev-parse --abbrev-ref HEAD # must be "develop"
git fetch origin
git diff --quiet develop origin/develop  # must be in sync
```

If any check fails, stop and ask the user to resolve.

### Step 3 — Verify CI is green on develop

```bash
gh run list --branch develop --limit 5 --json conclusion,name,status
```

The latest completed runs must all be `conclusion: success`. If not, stop.

### Step 4 — Summarize

Print what you're about to do, then continue: preparing the release PR is reversible.
- Version: `<version>`
- Phase: `<phase-label>`
- Issues delivered: N (from phase-review output)

### Step 5 — Create release branch

```bash
git checkout -b release/<version>
```

### Step 6 — Update CHANGELOG.md

Add a new version entry near the top (after any `## [Unreleased]` section, before the previous release). Follow the format used by earlier entries in the file — **read CHANGELOG.md first** and match the style exactly. Typical shape:

```markdown
## [<version>] — <YYYY-MM-DD> — <phase description>

### Added
- ...

### Changed
- ...

### Fixed
- ...
```

**Semver gate (ADR-0018).** A patch version (`x.y.Z`, Z > 0) must carry no `**BREAKING:**`
entry. If the entries since the last tag include one, stop and ask the user to release a
minor version instead.

Draw entries from the merged PRs since the previous release tag. Generate with:

```bash
git log <previous-tag>..develop --oneline --no-merges
```

### Step 7 — Commit and push

```bash
git add CHANGELOG.md
git commit -m "release: <version> — <phase description>"
git push -u origin release/<version>
```

### Step 8 — Open draft PR to main

```bash
gh pr create --draft --base main --head release/<version> \
  --title "release: <version> — <phase description>" \
  --body "<body>"
```

PR body should include:
- Phase label
- Summary from phase-review
- Link to CHANGELOG diff
- Checklist: `[ ] CI green`, `[ ] CHANGELOG reviewed`, `[ ] Ready to tag`

### Step 9 — Release checkpoint (STOP)

Merging into `main` publishes to PyPI once tagged, and a publish cannot be undone, so this
is an owner checkpoint (CLAUDE.md §3). Output exactly:

> ⏸ Release checkpoint: PR #N (`release/<version>` → `main`) is ready for your merge.

**After the PR is merged**, tell the user to execute the post-merge steps manually:

```bash
# On main, after the PR is merged
git checkout main && git pull
git tag -a <version> -m "<phase description>"
git push origin <version>

# Backmerge main into develop
git checkout develop && git pull
git merge main
git push origin develop
```

Do NOT run these automatically — they remain user-driven (release tags are a high-consequence action, and the user may want to inspect the merged commit first).

## Notes

- **The tag creates the GitHub release** (`release.yml`), so do not run `gh release create`. Its notes are only a list
  of pull requests: finish it as [`RELEASING.md`](../../RELEASING.md#post-merge-tag--backmerge) says.
- If the user wants to preview the CHANGELOG diff before committing, show it first with `git diff CHANGELOG.md`.
- Version must be monotonically increasing — check `git tag --list 'v*' --sort=-v:refname | head -1` before proposing a version.
- Version scheme:
  - Phase releases → MINOR bump (e.g. `v0.2.0` → `v0.3.0`)
  - Hotfix to `main` → PATCH bump (e.g. `v0.3.0` → `v0.3.1`)

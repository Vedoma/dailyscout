# /phase-review - Audit Phase Completion

Audits a completed phase by cross-checking every closed issue against the code actually delivered on `develop`. This is the **blocking gate** before a `develop` → `main` release PR.

## Usage

```
/phase-review <phase-label>
```

## Parameters

- **phase-label**: The GitHub label identifying the phase, e.g. `phase:6-security`, `phase:7-testing`, `phase:8-release`

## Examples

```
/phase-review phase:7-testing
/phase-review phase:8-release
```

## Why this exists

**Historical incident (2026-04-13):** 5 issues (#43, #46, #49, #52, #53) across phases 7-8 were batch-closed as `COMPLETED` with no corresponding PRs merged to `develop`. The retroactive audit on 2026-04-14 caught this. This command automates that audit so the same gap cannot reopen.

## Behavior

Execute the following steps. Do NOT shortcut any step — this is a verification gate, not a summary.

### Step 1 — Enumerate closed issues for the phase

```bash
gh issue list \
  --repo Vedoma/dailyscout \
  --state closed \
  --label "<phase-label>" \
  --limit 100 \
  --json number,title,labels,closedAt,stateReason
```

### Step 2 — For each issue, verify delivery

For every issue returned, perform ALL of the following:

1. **Find the merged PR:**
   ```bash
   gh pr list --repo Vedoma/dailyscout --state all --search "<issue-number>" \
     --json number,title,state,mergedAt,headRefName,baseRefName
   ```
   Look for a PR that was `MERGED` to `develop` and references the issue (via `Closes #N` in body or title).

2. **Read the issue body** to extract the expected deliverables — file paths, workflow names, tests, documentation.
   ```bash
   gh issue view <number> --repo Vedoma/dailyscout --json title,body,stateReason
   ```

3. **Verify deliverables on `develop`:**
   - Use `Glob` / `Read` / `Grep` to confirm each expected file, test, workflow step, or config exists
   - For tests: verify assertions are actually present (not just a placeholder file)
   - For CI: confirm the step runs without `continue-on-error: true` unless the issue explicitly allowed it
   - For docs: confirm the content matches the issue's requirement

### Step 3 — Classify each issue

| Status | Criteria |
|--------|----------|
| **DELIVERED** | Merged PR found AND all deliverables exist on `develop` AND content matches issue intent |
| **PARTIAL** | Merged PR found, but deliverable is incomplete (e.g., test file exists but no meaningful assertions; CI step exists but is non-blocking when issue expected blocking) |
| **NOT DELIVERED** | No merged PR found OR expected deliverables missing from `develop` |

### Step 4 — Output the report

Print a markdown table:

```
## Phase Audit: <phase-label>

| # | Title | Status | Evidence |
|---|-------|--------|----------|
| #42 | E2E dry-run pipeline test | DELIVERED | tests/e2e/test_dry_run.py (PR #91) |
| #43 | E2E full pipeline + mock delivery | NOT DELIVERED | No file, no PR found |
| #49 | Fix mypy type errors | PARTIAL | mypy configured, but CI uses continue-on-error: true |

## Summary
- N DELIVERED
- N PARTIAL
- N NOT DELIVERED
```

### Step 5 — Gate outcome

- **All DELIVERED** → Report success. Phase is ready for release. Suggest the user run `/release <version> <phase-label>` next.
- **Any PARTIAL or NOT DELIVERED** → Stop. Refuse to proceed. Tell the user to:
  1. Reopen each flagged issue (`gh issue reopen <N> --comment "Re-opened after phase-review audit on <date>"`)
  2. Create a new feature branch and PR to close the gap
  3. Re-run `/phase-review` once the gap PRs are merged

**Do not suggest a release until every issue is DELIVERED.**

## Notes

- This command is read-only — it never modifies the repo, never closes or reopens issues automatically
- The user makes all reopen/fix decisions based on the report
- When in doubt between PARTIAL and DELIVERED, classify as PARTIAL — false positives here are cheap, false negatives caused the original incident

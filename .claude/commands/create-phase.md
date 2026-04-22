# /create-phase - Create Phase Issues with Master Task

Creates a master (epic) issue and linked sub-issues for a project phase using GitHub's native sub-issues feature.

## Usage

```
/create-phase <phase-label> "<phase-title>" "<phase-description>"
```

## Parameters

- **phase-label**: GitHub label for the phase, e.g. `phase:10-arch`, `phase:P1-api`
- **phase-title**: Human-readable phase name, e.g. "Architecture Improvements"
- **phase-description**: Brief scope description to guide issue generation

## Examples

```
/create-phase phase:10-arch "Architecture Improvements" "Plugin registry pattern, Pydantic config validation, pipeline refactoring"
/create-phase phase:P1-api "API Foundation" "FastAPI setup, authentication, feeds CRUD, digest triggering"
```

## Behavior

Execute these steps in order. **Stop at every HITL checkpoint.**

### Step 1 - Validate inputs and check for duplicates

1. Detect the repository from the current working directory:
   ```bash
   gh repo view --json nameWithOwner --jq '.nameWithOwner'
   ```

2. Check if the phase label exists. If not, create it:
   ```bash
   gh label create "<phase-label>" --color "<pick-a-color>" --description "<phase-title>" --repo <owner/repo>
   ```

3. Check for existing open issues with the same label:
   ```bash
   gh issue list --repo <owner/repo> --label "<phase-label>" --state open --json number,title
   ```
   If issues already exist, **warn the user** and ask whether to proceed or abort. Do not silently create duplicates.

### Step 2 - Research and propose issues

Analyze the codebase and project context to generate a proposed set of issues:

1. Read `CLAUDE.md` for project structure, conventions, and phase strategy.
2. Read existing ADRs, issues, and code relevant to the phase description.
3. Based on the phase title and description, propose a list of sub-issues. For each, determine:
   - **Title** - clear, action-oriented (e.g. "Implement LLM adapter registry")
   - **Type label** - `type:feature`, `type:refactor`, `type:test`, `type:docs`, `type:ci`, `type:chore`
   - **Priority label** - `priority:high`, `priority:medium`, `priority:low`
   - **HITL flag** - add `hitl` label if the issue touches CI workflows, ADRs, license, or security
   - **Effort estimate** - rough hours
   - **Brief scope** - 1 sentence on what it delivers

### Step 3 - HITL checkpoint: propose issues

Present the full proposed list to the user. Format:

```
Proposed issues for <phase-label> "<phase-title>":

Master: [<phase-label>] <phase-title>
  1. <title> - <type>, <priority>, ~Nh
  2. <title> - <type>, <priority>, ~Nh
  ...

Total: N sub-issues + 1 master
```

Ask for explicit confirmation before creating. The user may:
- Approve as-is
- Request additions, removals, or changes
- Abort

**Do NOT create any issues until the user confirms.**

### Step 4 - Create master issue

Create the parent issue using `mcp__github__issue_write` or `gh issue create`:

**Title:** `[<phase-label>] <phase-title>`

**Body:**

```markdown
## Overview

<phase description expanded based on codebase analysis - 2-4 sentences>

## Scope

<bullet list of what this phase delivers at a high level>

## Sub-Issues

> Updated after sub-issues are created.

- [ ] #N - <title>
- [ ] #N - <title>
...

## Exit Criteria

All sub-issues delivered and verified via `/phase-review <phase-label>`.
```

**Labels:** `<phase-label>`

Save the master issue number and ID for linking.

### Step 5 - Create sub-issues

For each approved sub-issue, create it with this template:

**Body:**

```markdown
## Overview

<1-3 sentences: what this delivers and why it matters in the context of the phase>

## Acceptance Criteria

- [ ] <specific, verifiable deliverable>
- [ ] <specific, verifiable deliverable>
- [ ] Tests added/updated
- [ ] Documentation updated (if user-facing)

## Technical Notes

<implementation hints: files to modify, patterns to follow, existing code to reuse>
<reference specific file paths where relevant>

## Dependencies

- Parent: #<master-issue-number>
- Blocked by: <issue numbers, or "None">
- Blocks: <issue numbers, or "None">

## Effort

~N hours
```

**Labels:** `<phase-label>`, `<type-label>`, `<priority-label>`, and `hitl` if applicable.

### Step 6 - Link sub-issues to master

After all sub-issues are created:

1. Use `mcp__github__sub_issue_write` (method: `add`) to link each sub-issue to the master issue. This requires the sub-issue **ID** (not number) - fetch it via:
   ```bash
   gh api repos/<owner>/<repo>/issues/<number> --jq '.id'
   ```

2. Update the master issue body to replace placeholder issue numbers with actual numbers in the checklist.

### Step 7 - Summary

Output:

```
Created N+1 issues for <phase-label>:

Master: #<N> - [<phase-label>] <phase-title>
  Sub-issues:
    #<N> - <title>
    #<N> - <title>
    ...

View: https://github.com/<owner>/<repo>/issues/<master-number>
```

## Sub-Issue Template Reference

The sub-issue template has 5 sections. All are required except Dependencies (which can say "None"):

| Section | Purpose |
|---------|---------|
| **Overview** | What and why - 1-3 sentences |
| **Acceptance Criteria** | Checklist of verifiable deliverables |
| **Technical Notes** | Implementation hints, file paths, patterns to reuse |
| **Dependencies** | Parent link, blocked by, blocks |
| **Effort** | Estimated hours |

## Notes

- This command is compatible with `/phase-review` - sub-issues get the phase label, so the audit gate works unchanged.
- The master issue is NOT counted by `/phase-review` - only sub-issues are deliverables.
- Issues are created via the GitHub API, not as local files. No branch or commit is needed.
- The command analyzes the codebase to generate relevant issues - it is not hardcoded. The same command works for any phase in any project.
- Rate limiting: add a 1-second sleep between issue creation calls to avoid hitting GitHub API limits.

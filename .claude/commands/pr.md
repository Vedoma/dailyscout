# /pr - Create Pull Request

Creates a draft pull request with proper formatting.

## Usage

```
/pr "<title>" --closes <issue> [--adr <number>]
```

## Parameters

- **title**: PR title in conventional commit format
- **--closes**: Issue number the PR delivers. **Required for `feat` and `fix` PRs.** Optional for `docs`, `chore`, `ci`, `style`, `refactor`, `test`.
- **--adr**: Optional ADR reference number

## Examples

```
/pr "feat(core): add NewsArticle dataclass with validation" --closes 12
/pr "feat(llm): add OpenAI adapter" --closes 4 --adr 0003
/pr "fix(delivery): handle Slack webhook timeouts" --closes 88
/pr "docs(adr): add plugin architecture decision"
```

## Behavior

1. Validates branch is not main
2. **Validates `--closes` is present for `feat` and `fix` PRs** — refuse to create the PR otherwise. This enforces the audit trail between closed issues and delivered code (see `/phase-review`).
3. Pushes current branch to origin
4. Creates draft PR with:
   - Title in conventional format
   - Auto-generated description template
   - `Closes #<N>` line in the body (so GitHub auto-closes the issue on merge)
   - ADR reference if provided
5. Opens PR URL in browser

## PR Description Template

```markdown
## What
Brief description of the change.

## Why
Motivation and context.

## How
Implementation approach.

## Testing
- [ ] Unit tests added/updated
- [ ] Integration tests (if applicable)
- [ ] Manual testing performed

## Related Issue
Closes #<N>

## ADR Reference
Related to ADR-XXXX (if applicable)

## Checklist
- [ ] Tests pass
- [ ] Linting passes
- [ ] Documentation updated
- [ ] CHANGELOG updated (if user-facing)
```

**Note:** The `Closes #<N>` line triggers GitHub's auto-close on merge. This creates the audit trail that `/phase-review` relies on — an issue should only be closed when a PR has delivered it.

## Notes

- All PRs are created as **drafts** and marked ready when complete
- The author merges into `develop` once the required checks pass and the test outcome is
  posted as a PR comment (CLAUDE.md §3); a release PR into `main` waits for the owner
- Never turn on GitHub auto-merge

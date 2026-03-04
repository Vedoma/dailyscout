# /pr - Create Pull Request

Creates a draft pull request with proper formatting.

## Usage

```
/pr "<title>" [--adr <number>]
```

## Parameters

- **title**: PR title in conventional commit format
- **--adr**: Optional ADR reference number

## Examples

```
/pr "feat(core): add NewsArticle dataclass with validation"
/pr "feat(llm): add OpenAI adapter" --adr 0003
/pr "fix(delivery): handle Slack webhook timeouts"
```

## Behavior

1. Validates branch is not main
2. Pushes current branch to origin
3. Creates draft PR with:
   - Title in conventional format
   - Auto-generated description template
   - ADR reference if provided
4. Opens PR URL in browser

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

## ADR Reference
Related to ADR-XXXX (if applicable)

## Checklist
- [ ] Tests pass
- [ ] Linting passes
- [ ] Documentation updated
- [ ] CHANGELOG updated (if user-facing)
```

## Notes

- All PRs are created as **drafts**
- Human approval required before merge
- Never auto-merge

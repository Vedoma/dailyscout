# /commit - Create Atomic Commit

Creates a conventional commit with proper formatting.

## Usage

```
/commit <type> <scope> <description>
```

## Parameters

- **type**: feat | fix | docs | style | refactor | test | chore | ci
- **scope**: core | llm | delivery | sources | docs | ci
- **description**: Short description (imperative mood)

## Examples

```
/commit feat core add NewsArticle dataclass
/commit fix delivery handle Slack rate limits
/commit docs adr add plugin architecture decision
/commit test llm add Claude adapter unit tests
```

## Behavior

1. Validates commit follows conventional format
2. Checks changed lines < 200
3. Stages relevant files
4. Creates commit with message: `type(scope): description`
5. Shows commit hash and summary

## Validation

Before committing, ensure:
- [ ] Tests pass: `pytest tests/ -v`
- [ ] Linting passes: `ruff check src/`
- [ ] One logical change only

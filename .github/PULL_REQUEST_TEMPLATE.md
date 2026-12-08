## Spec Compliance

<!-- The Spec Reference row is machine-checked by scripts/spec-lint.mjs. A PR that leaves
     it as the placeholder fails CI. Use real references, e.g. §3.2, or CHANGE-0004 §2.1. -->

| Field | Value |
|-------|-------|
| **Spec Reference** | §[section(s) from technical-spec.md — required] |
| **Task Reference** | TASK-XXX *(or "N/A")* |
| **ADR Reference** | ADR-XXXX *(or "N/A")* |
| **Milestone** | MX *(or "N/A")* |

### Spec Deviations

- [ ] **No deviations** — this PR implements exactly what the spec describes.

<!-- If the box above is unchecked, fill this table. An undocumented deviation blocks merge
     (constitution C2: spec overreach is a defect). -->

| Deviation | Reason | Spec Amendment Needed? |
|-----------|--------|------------------------|
|           |        | Yes (AMEND-ID) / No    |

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
- [ ] Tests derive from acceptance criteria, not from the implementation (C5)

## Related Issue

Closes #

## Checklist

- [ ] Tests pass (`uv run pytest tests/ -v`)
- [ ] Linting passes (`uv run ruff check src/`)
- [ ] Type checking passes (`uv run mypy src/dailyscout/`)
- [ ] Spec lint passes (`node scripts/spec-lint.mjs`)
- [ ] Documentation updated (if user-facing)
- [ ] CHANGELOG updated (if user-facing)

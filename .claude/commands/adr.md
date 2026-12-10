# /adr - Create Architecture Decision Record

Creates a new ADR using MADR template.

## Usage

```
/adr <number> "<title>"
```

## Parameters

- **number**: 4-digit ADR number (e.g., 0003)
- **title**: Short descriptive title (kebab-case for filename)

## Examples

```
/adr 0003 "LLM Adapter Pattern"
/adr 0004 "Delivery Adapter Pattern"
/adr 0005 "Source Plugin System"
```

## Behavior

1. Creates `docs/adr/NNNN-title.md` from template
2. Sets status to `proposed`
3. Fills in date
4. Opens file for editing
5. **Owner checkpoint**: acceptance is the owner's `/adr accept`; other work continues
   meanwhile

## ADR Lifecycle

```
proposed → accepted → [deprecated | superseded]
         ↘ rejected
```

## Template Structure

- **Title**: Clear, descriptive
- **Status**: proposed | accepted | rejected | deprecated | superseded
- **Context**: Why is this decision needed?
- **Decision**: What is the change?
- **Consequences**: Good, bad, neutral impacts

## Notes

- ADRs are accepted by the owner (CLAUDE.md §3)
- Reference ADRs in related implementation PRs
- Update status when decision changes

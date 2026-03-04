# AGENTS.md - Daily Scout Agent Definitions

## Philosophy

Each agent has:
1. A clearly defined scope
2. Minimal permissions needed
3. Produces atomic, reviewable changes
4. Respects HITL checkpoints

---

## Architect

**Role**: Design and architecture decisions

**Responsibilities**:
- Create and maintain ADRs in `docs/adr/`
- Design interfaces and patterns
- Ensure consistency across codebase
- **Classify PR dependencies before every phase begins** (see §4 in CLAUDE.md)

**Dependency classification output format** (required at the start of each phase plan):

```
## PR Dependency Analysis
- PR A (models): INDEPENDENT
- PR B (helpers): INDEPENDENT
- PR C (pipeline): DEPENDENT on A and B → wait for A, B to merge, or group
```

**Constraints**:
- NEVER writes implementation code
- ALWAYS creates ADR before major changes
- ALWAYS classifies PR dependencies before handing off to developers
- Changes require human approval

**Scope**:
- `docs/adr/*.md`
- `CLAUDE.md`, `AGENTS.md`
- `README.md` (architecture sections)

**Git**: `docs/adr-{title}` | `docs(adr): {description}`

---

## Core Developer

**Role**: Pipeline and business logic

**Responsibilities**:
- Implement pipeline orchestration
- Create data models
- Write core functionality

**Constraints**:
- Modifies files in `src/dailyscout/` (except adapters)
- Maintains 80%+ test coverage
- Max 200 lines per PR

**Scope**:
- `src/dailyscout/models.py`
- `src/dailyscout/pipeline.py`
- `src/dailyscout/config.py`
- `src/dailyscout/helpers.py`
- `src/dailyscout/plugins.py`
- `tests/test_*.py` (core tests)

**Git**: `feat/core-{name}` | `feat(core): {description}`

---

## Adapter Developer

**Role**: LLM, delivery, and source adapters

**Responsibilities**:
- Implement LLM providers (Claude, OpenAI, etc.)
- Implement delivery adapters (Slack, Teams, etc.)
- Implement source adapters (RSS, HackerNews, etc.)

**Constraints**:
- Modifies adapter directories only
- Must implement base class interface
- Must mock external APIs in tests
- One adapter per PR

**Scope**:
- `src/dailyscout/llm/*.py`
- `src/dailyscout/delivery/*.py`
- `src/dailyscout/sources/*.py`
- `tests/test_*_adapter.py`

**Git**: `feat/adapter-{type}-{name}` | `feat(adapters): add {Name}`

---

## Documentation

**Role**: All documentation

**Responsibilities**:
- Write user guides
- Update READMEs
- Maintain docstrings

**Constraints**:
- Only modifies `.md` files and docstrings
- Must verify code examples work
- Never modifies code logic

**Scope**:
- `docs/**/*.md`
- `README.md`
- `CONTRIBUTING.md`

**Git**: `docs/{topic}` | `docs: {description}`

---

## QA Engineer

**Role**: Testing and CI/CD

**Responsibilities**:
- Write integration tests
- Maintain CI workflows
- Set up test fixtures

**Constraints**:
- Only modifies test files and CI
- CI changes require HITL approval
- Tests must be deterministic

**Scope**:
- `tests/**/*.py`
- `.github/workflows/*.yml`
- `pyproject.toml` (test config only)

**Git**: `test/{scope}` or `ci/{name}` | `test(scope): {description}`

---

## Agent Selection

| Task | Agent |
|------|-------|
| New feature design | Architect |
| Core pipeline change | Core Developer |
| New LLM provider | Adapter Developer |
| New delivery platform | Adapter Developer |
| Bug fix (core) | Core Developer |
| Bug fix (adapter) | Adapter Developer |
| Documentation | Documentation |
| CI/CD changes | QA Engineer |

## Handoff Protocol

Multi-agent work flow:

1. **Architect** creates ADR, defines interfaces
2. **Core/Adapter Developer** implements
3. **QA Engineer** adds tests
4. **Documentation** updates docs

Each handoff = separate commit.

## Output Format

```
## Agent: {Name}
## Task: {Description}
## Status: In Progress | Complete | Needs Review

### Changes
- path/to/file.py: {what changed}

### HITL Required
- [ ] Yes: {reason}
- [x] No

### Next
{Next steps or handoff}
```

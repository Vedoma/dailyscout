# AGENTS.md - Daily Scout Agent Definitions

This file defines **who does what** (agent roles, below) and **how the work is sequenced**
(the SDD lifecycle, immediately following). The **normative** rules — the principles your
output must satisfy — live in [`constitution.md`](./constitution.md); read it first, it is
binding. The **operational** rules — branches, commits, PRs, owner checkpoints, the Phase Completion
Gate — live in [`CLAUDE.md`](./CLAUDE.md).

---

## The SDD lifecycle

Daily Scout runs in **change-based sustain** mode: the product shipped at v0.4.0 before SDD
was adopted, so there is no greenfield bootstrap to perform.

| Mode | When | Command | Produces |
| --- | --- | --- | --- |
| Baseline | Once, describing what already exists | `/spec` | `docs/spec/technical-spec.md`, `data-model.md`, `api-contracts.md` |
| Framing | Once, and on strategy shifts | `/brief`, `/prd` | `docs/product/brief.md`, `prd.md` |
| Planning | Per release train | `/plan` | `docs/plan/milestones.md`, `backlog.md` |
| **Sustain** | **Every subsequent change** | `/change` | `docs/changes/CHANGE-NNNN/` |
| Behaviour | Before building user-facing behaviour | `/discover`, `/acceptance` | `docs/spec/behavior/*.feature` |
| Decisions | Before a new contract or pattern | `/adr` | `docs/adr/NNNN-*.md` |
| Build | Per task | `/implement TASK-XXX` | `src/`, `tests/` |

**Do not edit the accepted spec ad hoc** (constitution C3). Every change is a delta —
`ADDED` / `MODIFIED` / `REMOVED` — that folds into the living spec on delivery and is then
archived to `docs/changes/archive/`, with a `SPEC_VERSION.md` bump.

Commands are defined in [`.claude/commands/`](./.claude/commands/) and back onto the
tool-agnostic prompt bodies in [`prompts/`](./prompts/); a non-Claude agent reads the
`prompts/` file directly.

## How to write (provenance rule)

You are drafting artifacts a human will accept, edit, or reject — never silently commit
your guesses as fact. In every generated document:

- Preserve what the author actually stated.
- Mark anything you inferred with `[INFERRED - CONFIRM]`.
- Mark any gap you cannot fill with `[OPEN - REQUIRES INPUT]` — never invent a plausible
  answer to make the document look finished.

**Ask, don't guess.** If a phase's inputs are missing or contradictory, ask clarifying
questions before drafting.

## What is actually enforced

Run `node scripts/spec-lint.mjs` before proposing a commit; each finding names the clause it
enforces. **Read the `Status` column in `constitution.md` before assuming a rule is
machine-checked** — C6 names a mechanism that does not exist, C3's check covers version
records and the change registry but not whether a spec edit carries an amendment, and C1's
Spec Reference check verifies presence, not that the reference resolves. Those clauses still
bind you; they are enforced by you and the reviewer rather than by CI.

Two traps worth knowing:

- While `docs/spec/technical-spec.md` contains the template placeholder, the linter is in
  **scaffold mode** and skips the project-level checks.
- A backlog task's `**Spec Reference**` value must not contain a `[` character, and each
  task needs at least two `- [ ]` acceptance-criteria checkboxes, or the check fails.

---

## Philosophy

Each agent has:
1. A clearly defined scope
2. Minimal permissions needed
3. Produces atomic, reviewable changes
4. Stops only at the owner checkpoints (CLAUDE.md §3)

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
- ADR acceptance is the owner's (CLAUDE.md §3)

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
- A CI change is proven on its own PR: the workflow runs, and a new gate is watched
  failing a throwaway PR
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

### Owner checkpoint
- [ ] Yes: {which one, CLAUDE.md §3}
- [x] No

### Next
{Next steps or handoff}
```

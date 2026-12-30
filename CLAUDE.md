# CLAUDE.md - Daily Scout Project Instructions

## Project Overview

**Daily Scout** is a self-hosted scout for the field you follow ("Reads ahead. Reports back."): it fetches articles from multiple sources, filters and scores them against the reader's profile using LLMs, remembers what it delivered, and reports back in digests and a knowledge base where every claim links to its source.

- **Repository**: `github.com/vedoma/dailyscout`
- **Organization**: Vedoma
- **License**: Apache 2.0
- **Status**: Open-source core (this repo)

## Architecture

Daily Scout is a single-shot batch CLI: one run fetches, scores, summarises, delivers and
exits, and an SQLite store remembers what it did. The knowledge base (`dailyscout kb`) is
built from that store. Only `dailyscout kb serve`, the MCP server, keeps running. The
specification is [`docs/spec/technical-spec.md`](./docs/spec/technical-spec.md).

### Extension points

Everything provider-specific is an adapter behind a base class, chosen by name in the
configuration:

| Kind | Base class | Built in | Entry-point group |
| --- | --- | --- | --- |
| Model | `LLMAdapter` | `claude`, `openai`, `gemini`, `litellm` | `dailyscout.llm` |
| Delivery | `DeliveryAdapter` | `slack`, `teams`, `googlechat`, `email` | `dailyscout.delivery` |
| Source | `SourceAdapter` | `rss`, `hackernews`, `x`, `papers` | `dailyscout.sources` |
| Store | `ArticleStore` | `sqlite` | `dailyscout.stores` |

- **The pipeline builds adapters only through the registry** in `plugins.py`
  ([ADR-0010](./docs/adr/0010-plugin-registry.md)). A built-in is imported when it is
  selected, so an optional SDK is needed only by those who use it.
- **Anyone can add an adapter from a package of their own,** through the entry-point group,
  without changing this repository.
- **The base classes and entry-point groups are public contracts**
  ([ADR-0018](./docs/adr/0018-semver-public-surfaces.md)). A change that breaks one is
  marked `**BREAKING:**`. A new method with a default breaks none.

[ADR-0001](./docs/adr/0001-apache2-licensing.md) records the licensing boundary, and
constitution C11 what it means here: this repository defines extension points, and does not
describe or plan the products built on them.

## Repository Structure

```
dailyscout/
├── CLAUDE.md                    # This file
├── AGENTS.md                    # Agent role definitions + SDD operating manual
├── constitution.md              # Binding principles (C1-C12)
├── SPEC_VERSION.md              # Spec version + amendment log
├── sdd.config.yml               # Which documents spec-lint requires
├── CONTRIBUTING.md, CODE_OF_CONDUCT.md, SECURITY.md, SUPPORT.md, RELEASING.md
├── README.md, CHANGELOG.md, LICENSE, NOTICE
├── pyproject.toml, uv.lock      # Package metadata and locked dependencies
├── Dockerfile                   # The published image
├── mkdocs.yml                   # The documentation site
├── config.example.json          # Example configuration
│
├── src/dailyscout/
│   ├── __init__.py              # __version__ (single source of the version)
│   ├── cli.py                   # Click CLI; `dailyscout --help` lists the commands
│   ├── pipeline.py              # One run: fetch, score, summarise, deliver
│   ├── plugins.py               # Registries + create_* factories (ADR-0010)
│   ├── config.py, config_schema.py   # Loading; declarative schema + validation
│   ├── models.py                # NewsArticle, Stake, Impact, Briefing and other values
│   ├── stakes.py, impact.py, alerts.py, coverage.py   # Impact on stakes (ADR-0034 to 0036)
│   ├── schedule.py, scored.py   # When a digest is due; what need not be scored again
│   ├── cost.py, price_list.py   # What a run costs, at the reader's prices
│   ├── safe_text.py             # Escaping untrusted text for each output (ADR-0019)
│   ├── llm/                     # LLMAdapter + claude, openai, gemini, litellm
│   ├── delivery/                # DeliveryAdapter + slack, teams, googlechat, email
│   ├── sources/                 # SourceAdapter + rss, hackernews, x, papers, combined
│   ├── store/                   # ArticleStore + the SQLite store (ADR-0011)
│   ├── report/                  # Period reports: builder + Markdown renderer (ADR-0012)
│   ├── kb/                      # Knowledge base: build, ask, trends, MCP server
│   └── feeds/                   # Bundled feeds, feed collections, papers catalog (data)
│
├── tests/                       # pytest, one module per feature or source module; e2e/
├── evals/, scripts/eval_*.py    # Opt-in evaluations against a real model (ADR-0021)
├── scripts/spec-lint.mjs        # Spec checks (stock Node)
│
├── docs/
│   ├── adr/                     # Architecture Decision Records (MADR)
│   ├── spec/, product/, plan/, changes/   # See "SDD layout" below
│   ├── mkdocs/                  # The documentation site's pages
│   ├── diagrams/                # The diagrams' source, drawn by build.py
│   └── repo-setup.md            # Required checks and GitHub settings
│
├── prompts/                     # Tool-agnostic prompt body per SDD phase
├── .claude/                     # Claude Code settings and /commands
└── .github/                     # Workflows, issue and PR templates, Dependabot
```

## Branch Strategy

```
main       ← stable releases only; never commit directly
  ↑          PR from develop after phase is complete & tested
develop    ← integration branch; all feature PRs target here
  ↑          PR from feat/* once checks pass and the test outcome is posted
feat/*     ← one branch per PR, branched from develop
fix/*      ← hotfixes, branched from main (backmerge to develop after)
```

- **Feature work**: `git checkout -b feat/scope-name develop`
- **Hotfix**: `git checkout -b fix/scope-name main`
- **Phase release**: PR from `develop` → `main` when all phase PRs are merged and CI is green

## Critical Rules

### 1. Commit Standards

- **Atomic commits**: ONE logical change per commit
- **Conventional commits**: `type(scope): description`
  - Types: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`, `ci`
  - Scopes: `core`, `llm`, `delivery`, `sources`, `docs`, `ci`
- **Max 200 lines** per commit (excluding generated files)
- **Always include tests** for new functionality

### 2. Pull Request Standards

- One feature/fix per PR — split whenever possible
- Feature PRs target **`develop`**; hotfix PRs target **`main`**
- PR title follows commit format
- PR description: What, Why, How, Testing
- Opened as **drafts**, marked ready when complete, and merged into `develop` by their author
  under §3

### 3. Delivery and owner checkpoints

The owner sets direction; agents deliver. On 2026-12-10 the owner replaced the per-PR
human stop: an agent opens, tests, documents and merges its own pull requests into
`develop`, and reaches the owner only at the checkpoints below.

**Before merging a PR into `develop`:**

1. **Required checks green** ([`docs/repo-setup.md`](./docs/repo-setup.md) §1). The
   `develop` ruleset enforces this, with no bypass.
2. **The tool exercised, not only pytest.** Run the CLI path the change touches, with
   offline or mocked providers when no credentials are available; for a workflow, watch
   it run, and for a new gate, watch a throwaway PR fail it. Post the outcome as a PR
   comment.
3. **Spec, docs and CHANGELOG** updated in the same PR when behaviour changes.
4. **Merge with `gh pr merge --merge`**, then close the issue by hand: `Closes #N` does not
   fire on a merge into `develop`.

Workflows, dependencies, `pyproject.toml` and plugin loading follow the same path: they
earn a stricter test, not a human stop. A dependency change also passes dependency review
and a run of the tool on the new versions. Never turn on GitHub auto-merge: the merge
follows the posted outcome, not the other way round.

**Owner checkpoints — stop and ask only for these:**

- **Releases:** merging into `main`, tagging, publishing to PyPI or a registry. A publish
  cannot be undone. Prepare the release PR (`/release`), then stop:

  > ⏸ Release checkpoint: PR #N (`release/<version>` → `main`) is ready for your merge.

- **ADR acceptance** (`/adr accept`). The ideas are the owner's; while an ADR waits, other
  work continues.
- **The licence and the constitution:** `LICENSE`, licensing (C11) and constitutional
  amendments, which need owner sign-off by the constitution's own rule.
- **What only the owner can do:** organisation and account settings beyond the agent's
  token, secrets, anything that costs money.
- **Irreversible or destructive actions outside this flow:** force-pushing, rewriting
  history, deleting releases, packages or branches with unmerged work.

### 4. PR Dependency Rule (Architect decides)

Before starting any sequence of PRs the **Architect** must classify each planned PR:

| Classification | Rule |
|---|---|
| **Independent** — PR B does not import or depend on PR A | Create separate PRs, each merged on its own under §3. Order doesn't matter. |
| **Dependent** — PR B requires code from PR A to exist | Either (a) wait for PR A to merge to `develop` before branching PR B, **or** (b) group A+B into a single PR with multiple commits and a clear explanation in the PR description. |

The classification must be stated explicitly in the phase plan or PR description. When in doubt, group rather than guess.

### 5. Phase Completion Gate (BLOCKING)

Before creating any `develop` → `main` release PR, you MUST:

1. Run `/phase-review <phase-label>` and confirm **every closed issue for that phase is DELIVERED** (not PARTIAL, not NOT DELIVERED).
2. If any issue is not delivered:
   - Reopen the issue: `gh issue reopen <N> --comment "Re-opened after phase-review audit on <YYYY-MM-DD>"`
   - Create a new feature branch and PR (with `Closes #<N>`) to close the gap
   - Do NOT proceed with the release
3. Only after all phase issues verify as DELIVERED, run `/release <version> <phase-label>`

**Why:** Historical incident (2026-04-13) — 5 Phase 7/8 issues were batch-closed as COMPLETED with no corresponding PRs merged. Detected retroactively on 2026-04-14 audit. The gate exists so this cannot repeat.

**Rule of thumb:** An issue is "delivered" only when a PR that references it via `Closes #<N>` has been merged to `develop` AND the deliverables are verifiable on the branch. The `/pr` command enforces `Closes #<N>` on `feat`/`fix` PRs to keep this audit trail intact.

### 6. License

All code in this repository is **Apache 2.0**.

- Permissive, enterprise-friendly
- Includes patent grant protection
- No copyleft requirements
- Commercial use allowed

### 7. Code Quality

- Python: PEP 8, type hints, docstrings
- Testing: pytest, 80%+ coverage
- Linting: `ruff check src/`
- Formatting: `ruff format src/`

### 8. ADR Process

- Use MADR template in `docs/adr/`
- Number sequentially: `0001-title.md`
- Status: `proposed` → `accepted` | `rejected` | `deprecated`
- Reference ADRs in related PRs

#### ADR-first rule (blocking pre-condition)

Before opening any implementation PR that introduces a **new interface, config key contract,
architectural pattern, or non-obvious technology choice** — create the relevant ADR(s) first
(status: `proposed`) and have the owner accept it (§3). Implementation without a preceding ADR for
decisions that meet this bar is a process violation.

**The test:** *"Would a new team member ask WHY we did this?"*
If yes → ADR first.
If no (bug fix, trivial config extension, implementation that follows an already-decided
pattern) → no ADR needed.

ADRs are **immutable once accepted** — never edit content, only status.
Superseding a past decision = new ADR + mark old one as `superseded by ADR-XXXX`.

## Quick Reference

| Task | Command |
|------|---------|
| Install / sync deps | `uv sync` |
| Run tests | `uv run pytest tests/ -v` |
| Run pipeline | `uv run dailyscout run` |
| Validate config | `uv run dailyscout check` |
| Period report | `uv run dailyscout report --since 30d` |
| Lint | `uv run ruff check src/` |
| Format | `uv run ruff format src/` |
| New feature branch | `git checkout -b feat/scope-description develop` |
| New hotfix branch | `git checkout -b fix/scope-description main` |
| Create feature PR | `gh pr create --draft --base develop` |
| Audit phase completion | `/phase-review phase:N-name` |
| Cut phase release | `/release vX.Y.Z phase:N-name` |
| Create phase-release PR | `gh pr create --draft --base main` |

## Spec-Driven Development (SDD)

This repository is driven spec-first, using the
[sdd-starter](https://github.com/Vedoma/sdd-starter) scaffold. **This file stays the
operational authority** — branch strategy, commit standards, owner checkpoints and the Phase
Completion Gate above are unchanged. The SDD layer sits beneath it and answers a different
question: not *how work moves*, but *what the work must satisfy*.

The binding principles live in `constitution.md`, imported below so they are loaded in every
turn — not only inside a `/`-command:

@constitution.md

### Mode: brownfield

Daily Scout was already at v0.4.0 when SDD was adopted, so the greenfield phase order does
not apply as-is:

- `docs/spec/technical-spec.md` is the **living spec of what is already true** — the shipped
  pipeline, adapters, CLI and config.
- New work arrives as a **delta** under `docs/changes/CHANGE-NNNN/`, which folds into the
  living spec on delivery and is then archived. Do not edit an accepted spec ad hoc (C3).
- `docs/product/{brief,prd}.md` carry the product framing the deltas serve.

### SDD layout

```
constitution.md              # binding principles (C1-C12), imported above
SPEC_VERSION.md              # spec version + amendment log
sdd.config.yml               # which documents are mandatory (read by spec-lint)
docs/product/                # brief.md, prd.md
docs/spec/                   # technical-spec.md (SSoT), data-model.md, api-contracts.md
docs/spec/behavior/          # *.feature acceptance scenarios (@AC- ids)
docs/plan/                   # milestones.md, backlog.md (TASK-NNN)
docs/changes/                # CHANGE-NNNN deltas (+ archive/)
prompts/                     # tool-agnostic prompt body per phase
scripts/spec-lint.mjs        # enforcement backbone (stock Node, no deps)
```

### Commands

`/brief`, `/prd`, `/discover`, `/spec`, `/design`, `/acceptance`, `/plan`, `/change`,
`/amend`, `/implement`. The existing `/adr`, `/commit`, `/pr`, `/release` and
`/phase-review` commands are unchanged and remain the ones to use.

### Local checks

Run `node scripts/spec-lint.mjs` from the repository root before proposing a commit; each
finding names the clause it enforces. Optionally enable the hook with
`git config core.hooksPath .githooks`. Note that while `docs/spec/technical-spec.md` still
contains the template placeholder, the linter runs in **scaffold mode** and skips the
project-level checks.

### ADR convention

Daily Scout keeps its established `docs/adr/NNNN-title.md` numbering with a `## Status`
section. ADR-0001..0009 are accepted and therefore immutable (C4), so `spec-lint` was
adapted to this repository rather than the ADRs being renamed. New ADRs from 0010 follow
the same numbering.

## Related Documents

- [constitution.md](./constitution.md) - Binding principles (C1-C12)
- [AGENTS.md](./AGENTS.md) - Agent role definitions + SDD operating manual
- [CONTRIBUTING.md](./CONTRIBUTING.md) - Contribution guidelines
- [docs/adr/](./docs/adr/) - Architecture Decision Records
- [docs/profiles.md](./docs/profiles.md) - How `sdd.config.yml` resolves to required docs
- [docs/repo-setup.md](./docs/repo-setup.md) - GitHub settings the constitution assumes

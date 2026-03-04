# CLAUDE.md - Daily Scout Project Instructions

## Project Overview

**Daily Scout** is an AI-powered news curation platform that fetches articles from multiple sources, filters and scores them using LLMs, and delivers curated digests to various platforms.

- **Repository**: `github.com/vedoma/dailyscout`
- **Organization**: Vedoma
- **License**: Apache 2.0
- **Status**: Open-source core (this repo)

## Architecture

### Two-Repository Strategy

```
PUBLIC (this repo):
github.com/vedoma/dailyscout (Apache 2.0)
├── Core pipeline (fetch → filter → score → summarize → deliver)
├── LLM adapters (Claude, OpenAI, Gemini, LiteLLM)
├── Delivery adapters (Slack, Teams, Email, etc.)
├── Source adapters (RSS, HackerNews, Reddit)
└── Plugin system for extensibility

PRIVATE (future, separate repo):
github.com/vedoma/dailyscout-premium (proprietary)
├── Web portal (Astro)
├── Subscription system
├── Premium plugins
└── Depends on: dailyscout package
```

### Why This Approach

- **Clean IP separation**: No risk of accidentally publishing proprietary code
- **Simple workflow**: No monorepo sync tooling needed
- **Plugin architecture**: Premium features extend core via plugins
- **Enterprise-friendly**: Apache 2.0 has zero friction for adoption

## Repository Structure

```
dailyscout/
├── CLAUDE.md                    # This file
├── AGENTS.md                    # Agent role definitions
├── CONTRIBUTING.md              # Contribution guidelines
├── CODE_OF_CONDUCT.md           # Contributor Covenant
├── LICENSE                      # Apache 2.0
├── README.md                    # Project overview
├── CHANGELOG.md                 # Version history
│
├── .claude/                     # Claude Code configuration
│   ├── settings.json
│   └── commands/
│       ├── commit.md
│       ├── pr.md
│       └── adr.md
│
├── docs/
│   └── adr/                     # Architecture Decision Records (MADR)
│       ├── 0000-template.md
│       ├── 0001-apache2-licensing.md
│       └── 0002-plugin-architecture.md
│
├── src/dailyscout/
│   ├── __init__.py
│   ├── models.py                # NewsArticle, ScoredArticle, etc.
│   ├── pipeline.py              # Core orchestration
│   ├── config.py                # Configuration loading
│   ├── helpers.py               # Utilities
│   ├── plugins.py               # Plugin loading mechanism
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── base.py              # LLMAdapter ABC
│   │   └── claude.py            # ClaudeAdapter
│   ├── delivery/
│   │   ├── __init__.py
│   │   ├── base.py              # DeliveryAdapter ABC
│   │   └── slack.py             # SlackAdapter
│   └── sources/
│       ├── __init__.py
│       ├── base.py              # SourceAdapter ABC
│       └── rss.py               # RSSSource
│
├── tests/                       # Mirror src/ structure
│   ├── __init__.py
│   ├── test_models.py
│   ├── test_pipeline.py
│   └── ...
│
├── feeds/
│   └── default.json             # Default RSS feeds
│
├── runner.py                    # CLI entrypoint
├── config.example.json          # Example configuration
├── pyproject.toml               # Package metadata
│
├── .github/
│   ├── workflows/
│   │   ├── ci.yml
│   │   └── daily-digest.yml
│   ├── ISSUE_TEMPLATE/
│   └── PULL_REQUEST_TEMPLATE.md
│
└── .gitignore
```

## Critical Rules

### 1. Commit Standards

- **Atomic commits**: ONE logical change per commit
- **Conventional commits**: `type(scope): description`
  - Types: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`, `ci`
  - Scopes: `core`, `llm`, `delivery`, `sources`, `docs`, `ci`
- **Max 200 lines** per commit (excluding generated files)
- **Always include tests** for new functionality

### 2. Pull Request Standards

- One feature/fix per PR
- PR title follows commit format
- PR description: What, Why, How, Testing
- All PRs created as **drafts**, require human approval

### 3. Human-in-the-Loop (HITL)

**ALWAYS pause and request review before:**
- Modifying LICENSE file
- Changes to pyproject.toml dependencies
- Any changes to .github/workflows/
- Creating or modifying ADRs
- Changes to plugin loading mechanism

**NEVER auto-merge** - all PRs require human approval.

### 4. License

All code in this repository is **Apache 2.0**.

- Permissive, enterprise-friendly
- Includes patent grant protection
- No copyleft requirements
- Commercial use allowed

### 5. Code Quality

- Python: PEP 8, type hints, docstrings
- Testing: pytest, 80%+ coverage
- Linting: `ruff check src/`
- Formatting: `ruff format src/`

### 6. ADR Process

- Use MADR template in `docs/adr/`
- Number sequentially: `0001-title.md`
- Status: `proposed` → `accepted` | `rejected` | `deprecated`
- Reference ADRs in related PRs

## Quick Reference

| Task | Command |
|------|---------|
| Run tests | `pytest tests/ -v` |
| Run pipeline | `python runner.py` |
| Lint | `ruff check src/` |
| Format | `ruff format src/` |
| Create branch | `git checkout -b feat/scope-description` |
| Create PR | `gh pr create --draft` |

## Related Documents

- [AGENTS.md](./AGENTS.md) - Agent role definitions
- [CONTRIBUTING.md](./CONTRIBUTING.md) - Contribution guidelines
- [docs/adr/](./docs/adr/) - Architecture Decision Records

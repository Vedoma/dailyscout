# ADR-0007: MkDocs Material as Documentation Tooling

## Status

accepted

## Context

Daily Scout needs a documentation site to host user-facing reference material (quickstart,
configuration, CLI) and extension guides (custom adapters). The project currently has only
markdown files in the repo root and `docs/adr/`.

Two viable options were evaluated:

| Option | Language | Key strength |
|--------|----------|-------------|
| **MkDocs Material** | Python | Native to existing uv/pytest/ruff toolchain; `mkdocstrings[python]` for auto-API-docs |
| **Astro Starlight** | Node.js | Beautiful defaults, MDX components, Astro ecosystem |

### Evaluation criteria

1. **Toolchain fit** — Does it integrate with the existing Python build/dev workflow?
2. **Auto-API-docs path** — Can we generate reference docs from Google-style docstrings?
3. **Ecosystem precedent** — What do comparable Python OSS projects use?
4. **Dependency footprint** — Does it require a new runtime (Node.js)?

## Decision

We will use **MkDocs Material** for the documentation site.

### Rationale

- **Python-native**: Installs via `uv sync --group docs` alongside the existing dev toolchain.
  No Node.js, no `package.json`, no second package manager.
- **mkdocstrings[python]**: Enables future auto-generated API reference directly from the
  Google-style docstrings standardised in issue #36. This is the primary technical
  differentiator — Starlight has no equivalent for Python docstrings.
- **Ecosystem standard**: FastAPI, Pydantic, uv, Ruff, and most modern Python OSS projects
  use MkDocs Material. Contributors will recognise the conventions immediately.
- **Markdown-first**: Existing `docs/adr/*.md` files work as-is with zero conversion. Starlight
  would require MDX migration for any interactive elements.

### Implementation

- `mkdocs.yml` at project root with nav skeleton
- `docs/` directory for all content (already exists for ADRs)
- GitHub Pages deployment via `peaceiris/actions-gh-pages@v4`
- `[dependency-groups] docs` in `pyproject.toml`

## Consequences

### Positive

- Zero new runtime dependencies (Python-only)
- Direct path to auto-generated API docs from docstrings
- Familiar to Python OSS contributors
- Existing markdown files need no conversion

### Negative

- Less visual polish out-of-the-box compared to Starlight
- Theming customisation requires CSS overrides rather than component-level control
- No MDX component system for interactive docs elements

### Neutral

- MkDocs Material is free for all features we need (search, tabs, admonitions, code blocks)
- The Material theme is actively maintained with regular releases

## References

- [MkDocs Material](https://squidfunk.github.io/mkdocs-material/)
- [mkdocstrings](https://mkdocstrings.github.io/)
- [Astro Starlight](https://starlight.astro.build/)
- Issue #29: Documentation site scaffold
- Issue #36: Standardize docstrings (enables mkdocstrings path)

# ADR-0005: Click CLI as the Package Entry Point and JSON as the Config Format

## Status

accepted (retroactive — documents decision made in Phase 3)

## Context

The original `runner.py` was a one-line shim (`pipeline.run()`) with no flags, no subcommands,
and no discoverability. Users had to read source code to understand invocation. The project
needed:

1. A proper CLI with subcommands (`run`, `init`, and future `wizard`/`validate`).
2. Config resolution with a predictable priority order.
3. A scaffold command (`init`) that writes a starter config without requiring the user to locate
   and copy `config.example.json`.
4. A config format decision, since `init` would generate and users would edit the file.

**Alternatives evaluated for the CLI framework:**

| Option | Notes |
|---|---|
| `argparse` (stdlib) | Rejected — no ergonomic subcommand support; verbose boilerplate for help text |
| `Typer` | Rejected — thin wrapper over Click; adds a dependency for zero benefit at two subcommands |
| `Click` | **Chosen** — first-class subcommand groups, clean decorator API, stable, widely used |

**Alternatives evaluated for the config format:**

| Option | Notes |
|---|---|
| TOML | Rejected — `tomllib` (stdlib, Python 3.11+) is **read-only**; writing requires `tomli-w` (extra dep). The planned config wizard will generate config programmatically, so human editability of the initial file is not a deciding factor. |
| YAML | Rejected — extra dependency (`PyYAML`); implicit typing footguns |
| JSON | **Chosen** — zero extra deps; universal tooling; already used by `feeds/default.json` |

## Decision

- **Click** is used as the CLI framework, registered via `[project.scripts]` in `pyproject.toml`
  so `dailyscout run` / `dailyscout init` work after `uv sync`.
- **`runner.py` is deleted** — the entry point is the `dailyscout` console script only.
- The `run` subcommand resolves config via the following priority chain:
  1. `--config` flag (explicit path)
  2. `DAILYSCOUT_CONFIG` environment variable
  3. Default path (`~/.dailyscout/config.json` or equivalent)
- The `init` subcommand writes the canonical `_DEFAULT_CONFIG` dict directly as JSON.
  It does **not** copy `config.example.json`, making `_DEFAULT_CONFIG` the single source of
  truth for the starter config. `init` is idempotent (no-op if config already exists).
- **JSON** is chosen as the config format for the reasons above.

## Consequences

### Positive

- `dailyscout run` and `dailyscout init` work out of the box after `uv sync`.
- `init` is idempotent — safe to run repeatedly.
- Future subcommands (`wizard`, `validate`) slot in as new Click commands with no structural
  changes.
- JSON config has zero additional runtime dependencies.

### Negative

- `click>=8.1` added as a runtime dependency.

### Neutral

- `config.json` stays JSON for the foreseeable future; revisit only if a config wizard with
  comments/sections becomes a hard requirement (at which point TOML + `tomli-w` would be
  the natural choice).

## References

- Phase 3 implementation PR: #19 (feat/cli)
- `src/dailyscout/cli.py` — Click entry point implementation
- `pyproject.toml` — `[project.scripts]` registration

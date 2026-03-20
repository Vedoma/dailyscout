# Changelog

All notable changes to Daily Scout are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [0.2.1] — 2026-03-20 — Phase 5 Documentation

### Added
- **Documentation site** — MkDocs Material scaffold with GitHub Pages deployment workflow (`docs.yml`)
- `docs/getting-started/quickstart.md` — 5-minute getting started guide with troubleshooting table
- `docs/reference/configuration.md` — complete config reference: all keys, tabbed LLM/delivery examples, model routing, user context, env vars, feed sources
- `docs/reference/cli.md` — CLI reference with flags, exit codes, CI/cron examples (including GitHub Actions workflow)
- `docs/guides/custom-llm-adapter.md` — step-by-step tutorial for building a custom LLM adapter
- `docs/guides/custom-delivery-adapter.md` — step-by-step tutorial for building a custom delivery adapter
- `docs/guides/custom-source-adapter.md` — step-by-step tutorial for building a custom source adapter
- `docs/adr/0007-documentation-tooling.md` — ADR: MkDocs Material over Astro Starlight
- `docs/adr/index.md` — ADR listing page for the docs site
- Google-style docstrings (Args, Returns, Raises) on all public functions and classes across 18 Python source files
- `pyproject.toml` `[dependency-groups] docs` — `mkdocs-material>=9.0`, `mkdocstrings[python]>=0.24`
- `pyproject.toml` `[project.urls] Documentation` — links to `https://vedoma.github.io/dailyscout/`
- `.gitignore` — excludes `site/` (MkDocs build output)

---

## [Unreleased] — Phase 3 Click CLI

### Added
- `src/dailyscout/cli.py` — Click CLI with two commands:
  - `dailyscout run` — executes the full pipeline; flags: `--config PATH`, `--dry-run`, `--verbose`
  - `dailyscout init` — scaffolds `config.json` from `config.example.json` in the current directory; skips if file already exists
- `pyproject.toml` `[project.scripts]` — `dailyscout = "dailyscout.cli:cli"` entry point (install via `uv sync`)
- `tests/test_cli.py` — 9 tests via Click `CliRunner` covering all flags, `DAILYSCOUT_CONFIG` env var fallback, exit-code propagation, and `init` file creation/skip logic

### Changed
- `pipeline.main()` — now accepts `config_path`, `dry_run`, and `verbose` parameters (all optional, backward-compatible zero-arg call still works)
- `pyproject.toml` — added `click>=8.1.0` to runtime dependencies

### Removed
- `runner.py` — legacy shim replaced by the `dailyscout` CLI entry point

---

## [Unreleased] — Phase 2 Housekeeping

### Added
- `pyproject.toml` — `authors`, `keywords`, `classifiers`, and `[project.urls]` (Homepage, Repository, Bug Tracker, Changelog) for PyPI readiness
- `README.md` — expanded delivery section: all four platforms (Slack, Teams, Google Chat, Email) documented with env vars; `delivery_platform` and `llm_provider` added to configuration table; architecture diagram updated to show all adapters
- `.github/workflows/ci.yml` — GitHub Actions CI; matrix Python 3.11 + 3.12; runs lint (`ruff check`), format check (`ruff format --check`), and tests (`pytest`) on push/PR to `main` and `develop`

---

## [Unreleased] — Phase 2 Multi-Platform Delivery

### Added
- `src/dailyscout/delivery/teams.py` — `TeamsAdapter` using Adaptive Cards webhook format; groups articles by category; no new deps (uses `requests`)
- `pipeline._build_delivery_adapter()` — delivery platform dispatch reading `delivery_platform` from config (default `"slack"`); mirrors `_build_llm_adapter()` pattern
- `config["delivery_platform"]` key (default `"slack"`) — set to `"teams"`, `"googlechat"`, or `"email"` to switch platforms
- `config.example.json` — documents all four delivery platform options with env var requirements
- `tests/test_delivery_slack.py` — 4 unit tests for `SlackAdapter` (previously untested)
- `tests/test_delivery_teams.py` — 4 unit tests for `TeamsAdapter`
- `docs/adr/0004-delivery-adapter-pattern.md` — ADR documenting config-based delivery platform dispatch; mirrors ADR-0003 pattern
- `src/dailyscout/delivery/email.py` — `EmailAdapter` using `smtplib`/`email.mime` (stdlib); plain text + HTML parts; `from_env()` classmethod; zero new deps
- `tests/test_delivery_email.py` — 5 unit tests for `EmailAdapter`
- `src/dailyscout/delivery/googlechat.py` — `GoogleChatAdapter` using simple `{"text": ...}` webhook format; no new deps (uses `requests`)
- `tests/test_delivery_googlechat.py` — 5 unit tests for `GoogleChatAdapter`

---

## [Unreleased] — Phase 1 Multi-LLM Support

### Changed (architecture)
- `docs/adr/0003-llm-adapter-pattern.md` — updated to document hybrid multi-LLM strategy: dedicated adapters for Anthropic, OpenAI, and Google Gemini; LiteLLM as catch-all for 100+ other providers; decision rules for when to build a new dedicated adapter; xAI Grok noted as future candidate

### Refactored (DRY)
- `src/dailyscout/llm/_shared.py` — new module with shared prompts (`FILTER_SYSTEM`, `SUMMARIZE_SYSTEM`), article formatters, and post-processing helpers (`apply_scores_to_batch`, `apply_summaries`, `ensure_fallback_summaries`)
- All four adapters (`claude`, `openai`, `litellm`, `gemini`) now import from `_shared` — eliminated 3 copies of each system prompt and the fallback summary loop

### Added (Gemini)
- `src/dailyscout/llm/gemini.py` — `GeminiAdapter` using `google-genai` SDK; default model `gemini-2.0-flash`
- `pyproject.toml` optional extra `gemini` (`uv sync --extra gemini`)
- Pipeline dispatch: `"llm_provider": "gemini"` now supported (reads `GOOGLE_API_KEY`)
- `config.example.json` — documents all four provider options with env var requirements
- `tests/test_llm_gemini.py` — 9 unit tests covering filtering, summarisation, fallbacks, and missing-dependency error

### Added (LiteLLM)
- `src/dailyscout/llm/litellm.py` — `LiteLLMAdapter` supporting 100+ providers via a single unified interface; model string selects provider (e.g. `"gpt-4o"`, `"claude-sonnet-4-5"`, `"gemini/gemini-1.5-pro"`, `"ollama/llama3"`)
- `pyproject.toml` optional extra `litellm` (`uv sync --extra litellm`)
- Pipeline dispatch: `"llm_provider": "litellm"` now supported
- `tests/test_llm_litellm.py` — 10 unit tests

---

### Added
- `src/dailyscout/llm/openai.py` — `OpenAIAdapter` using Chat Completions function calling; default model `gpt-4o`
- `docs/adr/0003-llm-adapter-pattern.md` — ADR documenting config-based provider dispatch
- `pyproject.toml` optional extra `openai` (`uv sync --extra openai`)
- `config["llm_provider"]` key (default `"claude"`) — set to `"openai"` to switch providers
- `pipeline._build_llm_adapter()` — provider dispatch reading `llm_provider` from config
- `tests/test_llm_openai.py` — 10 unit tests covering filtering, summarisation, fallbacks, and missing-dependency error

---

## [Unreleased] — Phase 0 Foundation

### Changed (process)
- Switched from pip to **uv** (Astral) for dependency management and execution
- `[project.optional-dependencies]` replaced with `[dependency-groups]` in `pyproject.toml` (PEP 735 / uv-native format)
- All dev commands now use `uv run …`; `uv sync` replaces `pip install -e ".[dev]"`

### Added
- `pyproject.toml` — installable package with hatchling build backend; runtime deps: `anthropic`, `feedparser`, `requests`; dev tooling: `pytest`, `ruff`
- `src/dailyscout/models.py` — `NewsArticle` dataclass
- `src/dailyscout/helpers.py` — `strip_html`, `_call_with_retry` with exponential backoff
- `src/dailyscout/config.py` — `load_config` (merges user overrides over defaults), `load_feed_sources`
- `src/dailyscout/llm/base.py` — `LLMAdapter` abstract base class
- `src/dailyscout/llm/claude.py` — `ClaudeAdapter` (filter + categorize + summarize via tool use)
- `src/dailyscout/delivery/base.py` — `DeliveryAdapter` abstract base class
- `src/dailyscout/delivery/slack.py` — `SlackAdapter` (Block Kit formatting + webhook delivery)
- `src/dailyscout/sources/base.py` — `SourceAdapter` abstract base class
- `src/dailyscout/sources/rss.py` — `RSSSource` (multi-feed fetch, dedup by URL and title)
- `src/dailyscout/pipeline.py` — main orchestration wiring all adapters together
- `tests/` — 20 unit tests for models, helpers, and config (pytest)
- `CLAUDE.md` — branch strategy (`develop` integration branch), explicit HITL stop rule, PR dependency classification rule
- `AGENTS.md` — Architect dependency classification template

### Changed
- `runner.py` — slimmed to a 7-line CLI shim (`from src.dailyscout.pipeline import main`)

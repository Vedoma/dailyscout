# Contributing to Daily Scout

Thank you for your interest in contributing to Daily Scout! This guide covers everything you need to get started.

## Prerequisites

- **Python 3.11+**
- **[uv](https://docs.astral.sh/uv/getting-started/installation/)** - fast Python package manager
- **Git** - with a GitHub account

## Getting Started

1. **Fork the repository** on GitHub
2. **Clone your fork** locally:
   ```bash
   git clone https://github.com/YOUR-USERNAME/dailyscout.git
   cd dailyscout
   ```
3. **Install dependencies**:
   ```bash
   uv sync
   ```
   To work with optional LLM providers, install their extras:
   ```bash
   uv sync --extra openai    # OpenAI adapter
   uv sync --extra gemini    # Google Gemini adapter
   uv sync --extra litellm   # LiteLLM adapter
   uv sync --all-extras      # everything
   ```
4. **Create a branch** from `develop`:
   ```bash
   git checkout -b feat/your-feature-name develop
   ```

## Development Workflow

### Running the Quality Suite

Before submitting a PR, run the full suite locally:

```bash
uv run ruff check src/              # lint
uv run ruff format --check src/     # format check
uv run mypy src/dailyscout/         # type check
uv run pytest tests/ -v --cov=src/dailyscout --cov-fail-under=80  # tests + coverage
```

### Code Style

- Follow PEP 8
- Use type hints
- Write docstrings for public functions and classes
- Run linting before committing:
  ```bash
  uv run ruff check src/
  uv run ruff format src/
  ```

### Testing

- Write tests for new functionality
- Maintain 80%+ code coverage
- Place unit tests in `tests/`, E2E tests in `tests/e2e/`
- What feeds, pages and models send is tested with random input
  (`tests/test_random_input.py`). A normal run always uses the same input. After a change to
  escaping, links, parsing or the validation of answers, search for new ones, about ten
  minutes: `HYPOTHESIS_PROFILE=deep uv run pytest tests/test_random_input.py`
- Run a quick check:
  ```bash
  uv run pytest tests/ -v
  ```

### Branch Strategy

- **Features**: `git checkout -b feat/scope-name develop`
- **Bug fixes**: `git checkout -b fix/scope-name develop` (or from `main` for hotfixes)
- All PRs target `develop` unless it's a hotfix targeting `main`

See [CLAUDE.md](./CLAUDE.md) for the full branch strategy.

### Commit Messages

We use [Conventional Commits](https://www.conventionalcommits.org/):

```
type(scope): description

[optional body]
```

**Types**: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`, `ci`

**Scopes**: `core`, `llm`, `delivery`, `sources`, `docs`, `ci`

**Examples**:
```
feat(llm): add OpenAI adapter
fix(delivery): handle Slack rate limits
docs: update quickstart guide
test(core): add pipeline integration tests
```

### Pull Requests

1. **One feature/fix per PR** - keep changes focused
2. **Write a clear description** - What, Why, How (the PR template will guide you)
3. **Reference related issues** - use `Closes #123` in the PR body
4. **Ensure CI passes** - all checks must be green before review
5. **Request review** - all PRs require approval before merge

## First-Time Contributors

Look for issues labeled [`good first issue`](https://github.com/Vedoma/dailyscout/labels/good%20first%20issue) - these are scoped for newcomers and have extra context in the description.

## Adding Adapters

Daily Scout is built around pluggable adapters. To add a new one:

### LLM Adapter

1. Create `src/dailyscout/llm/your_provider.py`
2. Implement the `LLMAdapter` base class (see `src/dailyscout/llm/base.py`)
3. Add a provider branch in `pipeline._build_llm_adapter()`
4. Add tests in `tests/test_llm_your_provider.py`
5. Update `config.example.json` and docs

### Delivery Adapter

1. Create `src/dailyscout/delivery/your_platform.py`
2. Implement the `DeliveryAdapter` base class (see `src/dailyscout/delivery/base.py`)
3. Add a platform branch in `pipeline._build_delivery_adapter()`
4. Add tests in `tests/test_delivery_your_platform.py`
5. Update `config.example.json` and docs

### Source Adapter

1. Create `src/dailyscout/sources/your_source.py`
2. Implement the `SourceAdapter` base class (see `src/dailyscout/sources/base.py`)
3. Wire it into the pipeline
4. Add tests
5. Update docs

See the existing adapters and the [custom adapter guides](https://vedoma.github.io/dailyscout/) for detailed examples.

## Architecture Decisions

Major changes require an Architecture Decision Record (ADR):

1. Copy `docs/adr/0000-template.md`
2. Fill in the template
3. Submit as a separate PR for discussion
4. Reference the ADR in implementation PRs

## License

By contributing, you agree that your contributions will be licensed under the Apache 2.0 License.

## Questions?

- Open an [issue](https://github.com/Vedoma/dailyscout/issues/new/choose) using the Question template
- Check the [documentation](https://vedoma.github.io/dailyscout/)
- Read [SUPPORT.md](./SUPPORT.md) for all support channels

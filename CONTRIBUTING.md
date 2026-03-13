# Contributing to Daily Scout

Thank you for your interest in contributing to Daily Scout! This document provides guidelines for contributing.

## Getting Started

1. **Fork the repository** on GitHub
2. **Clone your fork** locally:
   ```bash
   git clone https://github.com/YOUR-USERNAME/dailyscout.git
   cd dailyscout
   ```
3. **Install dependencies** (requires [uv](https://docs.astral.sh/uv/getting-started/installation/)):
   ```bash
   uv sync
   ```
4. **Create a branch** from `develop`:
   ```bash
   git checkout -b feat/your-feature-name develop
   ```

## Development Workflow

### Code Style

- Follow PEP 8
- Use type hints
- Write docstrings for public functions
- Run linting before committing:
  ```bash
  uv run ruff check src/
  uv run ruff format src/
  ```

### Testing

- Write tests for new functionality
- Maintain 80%+ coverage
- Run tests locally:
  ```bash
  uv run pytest tests/ -v
  ```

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

1. **One feature/fix per PR**
2. **Write a clear description**: What, Why, How
3. **Reference related issues**: `Fixes #123`
4. **Ensure CI passes**
5. **Request review**

## Adding Adapters

Daily Scout uses a plugin architecture. To add a new adapter:

### LLM Adapter

1. Create `src/dailyscout/llm/your_provider.py`
2. Implement `LLMAdapter` base class
3. Register with `@register("provider-name")`
4. Add tests in `tests/test_llm_your_provider.py`
5. Update docs

### Delivery Adapter

1. Create `src/dailyscout/delivery/your_platform.py`
2. Implement `DeliveryAdapter` base class
3. Register with `@register("platform-name")`
4. Add tests
5. Update docs

### Source Adapter

1. Create `src/dailyscout/sources/your_source.py`
2. Implement `SourceAdapter` base class
3. Register with `@register("source-name")`
4. Add tests
5. Update docs

## Architecture Decisions

Major changes require an Architecture Decision Record (ADR):

1. Copy `docs/adr/0000-template.md`
2. Fill in the template
3. Submit as a separate PR for discussion
4. Reference the ADR in implementation PRs

## License

By contributing, you agree that your contributions will be licensed under the Apache 2.0 License.

## Questions?

- Open an issue for bugs or feature requests
- Start a discussion for questions
- Join our Discord community

Thank you for contributing! 🎉

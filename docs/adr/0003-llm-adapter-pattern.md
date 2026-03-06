# ADR-0003: LLM Adapter Pattern and Provider Selection

## Status

accepted

## Context

Daily Scout needs to support multiple LLM providers (Claude, OpenAI, Gemini, LiteLLM) because
different users and organisations have access to different APIs. The core pipeline must remain
provider-agnostic while making it trivial for a user to switch providers without touching Python code.

Phase 0 introduced `LLMAdapter` as an abstract base class with two methods:
`filter_and_categorize` and `generate_summaries`. `ClaudeAdapter` is the only implementation.
We now need a convention for how the pipeline selects which adapter to instantiate at runtime.

Two approaches were considered:

1. **Simple config-based dispatch** — `pipeline.py` reads `config["llm_provider"]` and
   instantiates the appropriate adapter via an explicit `if/elif` block.
2. **Registry / factory** — adapters self-register via a decorator; the pipeline resolves the
   provider string through a lookup table.

## Decision

Use **simple config-based dispatch** in `pipeline.py`.

```python
# config.json
{ "llm_provider": "claude" }   # or "openai", "gemini", "litellm"
```

```python
# pipeline.py (pseudocode)
provider = config.get("llm_provider", "claude")
if provider == "openai":
    llm = OpenAIAdapter(api_key=os.environ["OPENAI_API_KEY"])
elif provider == "gemini":
    llm = GeminiAdapter(api_key=os.environ["GEMINI_API_KEY"])
elif provider == "litellm":
    llm = LiteLLMAdapter(model=config.get("litellm_model", "gpt-4o"))
else:
    llm = ClaudeAdapter(api_key=os.environ["ANTHROPIC_API_KEY"])
```

`"claude"` is the default when `llm_provider` is not set, preserving full
backwards-compatibility with existing `config.json` files.

Adding a new provider = one new `elif` branch + one new adapter file. No decorators, no
registries, no magic import side-effects.

A factory/registry will be reconsidered when the premium platform (dailyscout-premium) requires
runtime plugin loading. At that point ADR-0003 will be superseded.

## Consequences

### Positive

- Zero learning curve — the dispatch logic is plain Python any contributor can read in 10 seconds.
- Backwards-compatible — existing deployments need no `config.json` changes.
- Easy to extend — adding a provider is a two-file change (new adapter + one `elif`).
- Each provider's dependencies are optional imports; users only need to install what they use.

### Negative

- `pipeline.py` grows by a few lines with each new provider.
- No runtime discoverability of available providers (acceptable for now).

### Neutral

- The `LLMAdapter` ABC remains the authoritative contract; all providers must implement it fully.
- Provider-specific env vars (`OPENAI_API_KEY`, `GEMINI_API_KEY`, etc.) are documented in
  `config.example.json` and `README.md` alongside each adapter.

## References

- [ADR-0002: Plugin Architecture](0002-plugin-architecture.md)
- `src/dailyscout/llm/base.py` — `LLMAdapter` ABC
- Phase 1 action plan (PRs #11–#15) in `ACTION-PLAN.md`

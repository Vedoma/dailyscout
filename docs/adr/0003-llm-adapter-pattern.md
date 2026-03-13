# ADR-0003: LLM Adapter Pattern and Provider Selection

## Status

accepted

## Context

Daily Scout needs to support multiple LLM providers because different users and organisations have
access to different APIs, and each top-tier vendor ships differentiated capabilities that matter for
the pipeline:

- **Anthropic Claude** — extended thinking, tool use, vision, high reasoning quality
- **OpenAI** — o1/o3 reasoning models, Assistants API, native function calling
- **Google Gemini** — 1M-token context window, multimodal, grounding with Google Search
- **LiteLLM** — unified OpenAI-compatible interface to 100+ providers (Mistral, Cohere, Ollama,
  Together AI, Groq, etc.)

Phase 0 introduced `LLMAdapter` as an abstract base class with two methods:
`filter_and_categorize` and `generate_summaries`. `ClaudeAdapter` is the only implementation.
We now need a convention for how the pipeline selects which adapter to instantiate at runtime.

### Why not LiteLLM-only?

LiteLLM is excellent for breadth (100+ providers via a single API), but an intermediary layer
inevitably lags behind vendor SDK releases. When Anthropic ships extended thinking or Google ships
a new multimodal input type, the native SDK exposes the feature immediately; LiteLLM may take days
or weeks to add support. For Daily Scout's top-tier vendors, that lag is unacceptable.

### Why not dedicated adapters for every provider?

Building and maintaining a dedicated adapter has a real cost (implementation, tests, ongoing SDK
updates). For providers outside the top tier (Mistral, Ollama, Cohere, Groq, Together AI, …) the
feature parity difference is small, and LiteLLM already handles them well.

## Decision

**Hybrid strategy**: dedicated adapters for top-tier vendors; LiteLLM for everything else.

### Dedicated adapters (built and maintained in this repo)

| Provider | Adapter | Default model | Key differentiator |
|----------|---------|---------------|--------------------|
| Anthropic | `ClaudeAdapter` | `claude-sonnet-4-20250514` | Extended thinking, best tool use |
| OpenAI | `OpenAIAdapter` | `gpt-4o` | o1/o3 reasoning, Assistants API |
| Google | `GeminiAdapter` | `gemini-2.0-flash` | 1M context, multimodal, Search grounding |

### LiteLLM adapter (catch-all)

`LiteLLMAdapter` covers all other providers. The model string selects the provider:

```
"gpt-4o"                       → OpenAI       (needs OPENAI_API_KEY)
"claude-sonnet-4-5"            → Anthropic    (needs ANTHROPIC_API_KEY)
"gemini/gemini-1.5-pro"        → Google       (needs GEMINI_API_KEY)
"ollama/llama3"                → Ollama local (no key needed)
"mistral/mistral-large-latest" → Mistral      (needs MISTRAL_API_KEY)
```

See https://docs.litellm.ai/docs/providers for the full list.

### When to build a dedicated adapter vs. rely on LiteLLM

Build a dedicated adapter when **all three** of these are true:

1. The vendor ships a capability that is meaningfully differentiated (e.g. Gemini's 1M context,
   Anthropic's extended thinking, OpenAI's o1 reasoning).
2. LiteLLM cannot yet expose that capability cleanly (missing param, wrong schema, lag).
3. The Daily Scout pipeline can concretely benefit from the capability today or in the near term.

Do **not** build a dedicated adapter just because a vendor is popular. If LiteLLM handles it well,
use LiteLLM.

**Future candidate**: xAI Grok — currently handled by LiteLLM (OpenAI-compatible API). A dedicated
`GrokAdapter` would be justified if xAI ships native real-time web search or other capabilities
that LiteLLM cannot yet expose cleanly.

### Config-based dispatch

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
    llm = GeminiAdapter(api_key=os.environ["GOOGLE_API_KEY"])
elif provider == "litellm":
    llm = LiteLLMAdapter(model=config.get("litellm_model", "gpt-4o"))
else:
    llm = ClaudeAdapter(api_key=os.environ["ANTHROPIC_API_KEY"])
```

`"claude"` is the default when `llm_provider` is not set, preserving full backwards-compatibility
with existing `config.json` files.

### Hybrid pipelines

The pipeline supports mixing adapters. A future extension could use:
- `LiteLLMAdapter` with a cheap model (e.g. `ollama/llama3`) for batch pre-filtering
- `ClaudeAdapter` for deep analysis on the top-N candidates

This pattern is not implemented yet but the architecture supports it.

A factory/registry will be reconsidered if the premium platform (dailyscout-premium) requires
runtime plugin loading. At that point ADR-0003 will be superseded.

## Consequences

### Positive

- **Full feature access**: dedicated adapters expose every vendor capability without LiteLLM lag.
- **Zero learning curve**: the dispatch logic is plain Python any contributor can read in 10 seconds.
- **Backwards-compatible**: existing deployments need no `config.json` changes.
- **Easy to extend**: adding a provider is a two-file change (new adapter + one `elif`).
- **Breadth via LiteLLM**: users with niche providers (Mistral, Ollama, Groq, …) are covered.
- **Each provider's dependencies are optional imports**: users only install what they use.

### Negative

- `pipeline.py` grows by a few lines with each new dedicated adapter.
- Three codebases to keep up-to-date with vendor SDK changes (claude, openai, gemini).
- No runtime discoverability of available providers (acceptable for now).

### Neutral

- The `LLMAdapter` ABC remains the authoritative contract; all providers must implement it fully.
- Provider-specific env vars (`OPENAI_API_KEY`, `GOOGLE_API_KEY`, etc.) are documented in
  `config.example.json` and `README.md` alongside each adapter.

## References

- [ADR-0002: Plugin Architecture](0002-plugin-architecture.md)
- `src/dailyscout/llm/base.py` — `LLMAdapter` ABC
- `src/dailyscout/llm/claude.py` — Anthropic dedicated adapter
- `src/dailyscout/llm/openai.py` — OpenAI dedicated adapter
- `src/dailyscout/llm/gemini.py` — Google dedicated adapter
- `src/dailyscout/llm/litellm.py` — LiteLLM catch-all adapter

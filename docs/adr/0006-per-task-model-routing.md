# ADR-0006: Per-task Model Routing via model_filter and model_summarize

## Status

accepted (retroactive - documents decision made in Phase 4)

## Context

The original config used a single `model` key, applied uniformly to every LLM call in the
pipeline. In practice the pipeline makes two structurally different types of LLM calls:

| Call type | Characteristics |
|---|---|
| **Filter** | Structured classification task (relevant / not relevant). Short input, deterministic output, cheap. |
| **Summarize** | Prose generation. Quality-sensitive, user-facing output. Benefits from a stronger model. |

Using a single large/expensive model for both is wasteful. Using a single cheap model for both
degrades summary quality. A way to route each task to an appropriately capable model was needed.

**Alternatives evaluated:**

| Option | Reason rejected |
|---|---|
| Separate cheap-model pipeline stage | Adds a new abstraction and pipeline complexity. Overkill for two call sites that differ only in the model name. Can be revisited if multi-stage pipelines become a real requirement. |
| Per-adapter subclassing | Adapter proliferation; makes the config surface worse, not better. |
| Two config keys (`model_filter`, `model_summarize`) with fallback to `model` | Simple, self-describing, fully backwards-compatible. Chosen. |

## Decision

Two optional config keys are added alongside the existing `model` key:

```json
{
  "model": "claude-sonnet-4-6",
  "model_filter": "claude-haiku-4-5-20251001",
  "model_summarize": "claude-sonnet-4-6"
}
```

**Fallback chain** (evaluated at call time inside each adapter):

```
model_filter / model_summarize  →  model  →  adapter hardcoded default
```

- `model` is kept for backwards compatibility - a single override still works.
- `model_filter` and `model_summarize` are **not** added to `_DEFAULT_CONFIG`. Each adapter
  owns its hardcoded fallback, keeping defaults provider-agnostic.
- All four adapters (Claude, OpenAI, Gemini, LiteLLM) implement the identical pattern.

## Consequences

### Positive

- ~60–70% LLM cost reduction on filtering for Claude users (Haiku vs. Sonnet).
- Fully backwards compatible - existing configs with only `model` continue to work unchanged.
- Self-describing config keys; no new abstraction to learn.

### Negative

- All four adapter files required identical, mechanical changes (low risk, but spread across
  files).

### Neutral

- The `user_context` feature (Phase 4) injects context into prompts but does **not** change
  the model routing contract - it follows the pattern established here rather than requiring
  its own ADR.

## References

- Phase 4 implementation PR: #21 (feat/model-routing)
- `src/dailyscout/llm/claude.py`, `openai.py`, `gemini.py`, `litellm.py` - adapter implementations
- ADR-0003 - LLM adapter pattern (this ADR extends the config contract defined there)

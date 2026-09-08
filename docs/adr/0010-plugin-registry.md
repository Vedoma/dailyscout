---
status: 'accepted'
date: 2026-09-08
decision-makers: [akei9]
---

# ADR-0010: Lazy Plugin Registry with Entry-Point Discovery

## Status history

- 2026-09-07 - proposed by @akei9
- 2026-09-08 - accepted by @akei9 (#136), supersedes ADR-0002

## Context

[ADR-0002](0002-plugin-architecture.md) ("Plugin Architecture for Extensibility") is
`accepted`, but the architecture it specifies **was never built**. Writing the brownfield
baseline spec (#128) established the gap precisely:

| ADR-0002 specifies | Reality at v0.4.0 |
| --- | --- |
| `@register(...)` decorator | does not exist |
| `create_llm()` / `create_delivery()` / `create_source()` | do not exist |
| `src/dailyscout/plugins.py` | does not exist |
| entry-point discovery | no entry-point group is declared |
| `ScoredArticle`, `ArticleSummary`, `DigestContent` | do not exist |
| `score_articles` / `summarize_articles` | actually `filter_and_categorize` / `generate_summaries` |
| `format` / `send` | actually `format_message` / `deliver` |
| `fetch(hours_back, max_entries)` | actually `fetch(config)` |

Adapter selection is instead three hard-coded `if/elif` chains in `pipeline.py`. Three
consequences follow:

1. **A third party cannot add an adapter without editing core.** Subclassing the ABC is
   necessary but not sufficient — `pipeline.py` must also learn the new name. This
   contradicts constitution **C11**, under which this repository's job is to *define
   extension points*.
2. **Unknown names fail silently.** Any unrecognised `llm_provider` — including a typo —
   falls through to Claude, and any unrecognised `delivery_platform` falls through to Slack.
   A misconfigured run looks like a working one.
3. **Source adapters cannot be selected at all.** `pipeline.py` constructs `RSSSource()`
   directly; there is no `_build_source_adapter` and no config key.

**Why the specified design was never implementable as written.** `_build_llm_adapter` defers
each `from .llm.X import XAdapter` *inside* its branch, so an optional SDK is imported only
when that provider is selected. Only `anthropic` is a core dependency; `openai`,
`google-genai` and `litellm` are extras. A decorator-based registry requires importing every
adapter module at startup so the decorators run — which would import all three optional SDKs
unconditionally and raise `ImportError` for anyone who installed the package without extras.
ADR-0002 did not address this, and it is the load-bearing constraint here.

Issues #62–#65 scope the implementation. Per the ADR-first rule, the decision must be
recorded before they are built. Because accepted ADRs are immutable (**C4**), ADR-0002
cannot be corrected in place — it must be superseded.

## Decision Drivers

- **C11**: the OSS core defines extension points; a downstream consumer must be able to add
  an adapter without forking or patching core.
- Optional extras must keep working: selecting Claude must not import the OpenAI SDK.
- Misconfiguration must fail loudly rather than silently degrade to a default.
- The existing ABC method names are a shipped public contract; renaming them to match a
  never-implemented ADR would break real subclasses for no benefit.
- No new runtime dependency (**C9**).

## Considered Options

1. **Eager decorator registry** — ADR-0002 as written. Every adapter module is imported at
   startup so `@register` runs. *Rejected*: unconditionally imports every optional SDK,
   breaking the extras design for the majority of installs, and slows startup for a CLI that
   uses exactly one adapter per run.

2. **Lazy registry for built-ins plus entry-point discovery for third parties** — built-ins
   registered as `name → "module:attribute"` strings and imported on first use; external
   packages discovered through `importlib.metadata` entry points. *Chosen.*

3. **Entry points for everything, including built-ins** — the package declares entry points
   for its own adapters. *Rejected*: entry-point metadata only exists for an installed
   distribution, so a plain source checkout (`python -m src.dailyscout...`, and much of the
   test suite) would find no adapters at all.

4. **Keep the `if/elif` chains and document them as intentional.** *Rejected*: leaves C11
   unmet, keeps the silent-fallback bug, and #62–#65 are already scoped to remove them.

## Decision

Introduce `src/dailyscout/plugins.py` providing a generic `Registry` plus three instances —
one each for LLM, delivery and source adapters.

**Built-in adapters are registered lazily**, as an import path rather than an imported
object. The module is imported on first lookup, so an unselected provider's SDK is never
imported:

```python
LLM_REGISTRY.register_lazy("openai", "dailyscout.llm.openai:OpenAIAdapter")
```

**Third-party adapters are discovered through entry points**, using these groups:

| Group | Interface |
| --- | --- |
| `dailyscout.llm` | `LLMAdapter` |
| `dailyscout.delivery` | `DeliveryAdapter` |
| `dailyscout.sources` | `SourceAdapter` |

Discovery runs once, on first lookup. A third-party name that collides with a built-in is an
error rather than a silent override — shadowing a core adapter should be a deliberate act,
not an install-order accident.

**Factories** `create_llm(config)`, `create_delivery(config)` and `create_source(config)`
replace `_build_llm_adapter` / `_build_delivery_adapter` and the hard-coded `RSSSource()`.

**An unrecognised name raises**, listing the registered names. This replaces the current
silent fallback and is a deliberate behaviour change (see Consequences).

**Source selection gains a config key.** `source` defaults to `"rss"`, mirroring
`llm_provider` and `delivery_platform`. This closes the third gap above.

**The ABC method signatures are unchanged** — `fetch(config)`,
`filter_and_categorize(articles, config)`, `generate_summaries(articles, config)`,
`format_message(articles)`, `deliver(message)`. ADR-0002's alternative names are abandoned;
the shipped contract wins.

**Credential checking moves into the adapters.** Today `_build_llm_adapter` knows which
environment variable each provider needs, which is exactly the coupling the registry removes.
Each adapter becomes responsible for its own credentials, so a third-party adapter can
require credentials core has never heard of.

This ADR **supersedes ADR-0002**. On acceptance, ADR-0002's `## Status` section is updated to
`superseded by ADR-0010` — a status-only edit, which `CLAUDE.md` permits explicitly and C4
therefore does not forbid.

## Consequences

### Positive

- A third party can ship an adapter as a separate package with no change to core, which is
  what C11 requires of this repository.
- Optional extras keep working: only the selected adapter's module is imported.
- Misconfiguration fails immediately with the list of valid names.
- Source adapters become selectable, closing a gap the `if/elif` design never covered.
- `pipeline.py` loses roughly 90 lines of dispatch and stops knowing provider names.
- The spec, the ADRs and the code finally agree on the method names.

### Negative

- **Behaviour change:** a config that today silently runs on Claude because of a typo will
  now fail. That is the intent, but it is a breaking change for anyone unknowingly relying
  on it, and belongs in the changelog under a clear heading.
- Entry points execute third-party code on lookup. Installing a plugin is already a trust
  decision, but the registry makes that surface explicit and it should be documented.
- Lazy registration defers `ImportError` for a missing extra from startup to first use. The
  factory must therefore keep the existing guidance ("install it with `uv sync --extra …`").
- One more indirection between config and adapter for a reader to follow.

### Neutral

- ADR-0002 becomes `superseded`; its file content is untouched.
- #62–#65 are re-scoped against this ADR rather than ADR-0002.
- Whether premium or other downstream adapters use these entry points is out of scope for
  this repository (C11) — the extension point is defined here; who consumes it is not.

## Compliance

- [ ] `docs/spec/technical-spec.md` §3 and `docs/spec/api-contracts.md` §3.4 updated to
      describe the registry instead of recording its absence
- [ ] Enforcement mechanism: tests asserting an unknown name raises and lists valid names;
      a test asserting a lazily-registered adapter's module is not imported until selected
- [x] `docs/adr/README.md` registry row added
- [x] ADR-0002 marked `superseded by ADR-0010` **on acceptance of this ADR, not before**
- [ ] Changelog entry for the unknown-name behaviour change

## References

- Supersedes [ADR-0002](0002-plugin-architecture.md)
- [ADR-0003](0003-llm-adapter-pattern.md), [ADR-0004](0004-delivery-adapter-pattern.md) —
  the adapter patterns this registry dispatches to, both unaffected
- Baseline spec: `docs/spec/technical-spec.md` §9.3, `docs/spec/api-contracts.md` §3.4 (#128)
- Implementation issues: #62, #63, #64, #65 — and #132, which raised this
- Constitution C4 (ADR immutability), C9 (no lock-in), C11 (Apache 2.0 core boundary)

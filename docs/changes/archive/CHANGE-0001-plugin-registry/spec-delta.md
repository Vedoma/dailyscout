# Spec delta - CHANGE-0001

## ADDED - §3.4 Registration

Adapters are resolved through a registry rather than by hard-coded dispatch.

Built-in adapters are registered **lazily**, as an import path rather than an imported
object, so an unselected provider's SDK is never imported:

```python
LLM_REGISTRY.register_lazy("openai", "dailyscout.llm.openai:OpenAIAdapter")
```

Third-party adapters are discovered through entry points, using the groups
`dailyscout.llm`, `dailyscout.delivery` and `dailyscout.sources`. Discovery runs once, on
first lookup. A third-party name colliding with a built-in is an error rather than a silent
override.

Selection goes through `create_llm(config)`, `create_delivery(config)` and
`create_source(config)`. An unrecognised name raises an error listing the registered names.

Each adapter is responsible for its own credentials, so a third-party adapter may require
credentials core has never heard of.

## MODIFIED - §2.3 Source adapter

**Before:** `RSSSource` is the **only** source implementation. `pipeline.main()` constructs
it with no arguments, so the feed file is always the default one; the `feed_path` constructor
parameter is reachable only from tests. **There is no config key for the feed path**, and no
factory — selecting a different source requires editing `pipeline.py`.

**After:** `RSSSource` is the only source implementation shipped, and is registered under the
name `rss`. The source is selected by the `source` configuration key, which defaults to
`rss`, and is constructed through `create_source(config)`. The feed file path is settable
from configuration. Selecting a different source requires installing a package that
registers one, not editing `pipeline.py`.

## MODIFIED - §2.4 LLM adapters

**Before:** Four implementations — `claude` (default), `openai`, `gemini`, `litellm` —
selected by a hard-coded `if/elif` on `llm_provider`. **Any unrecognised value, including a
typo, silently falls through to Claude.**

**After:** Four implementations — `claude` (default), `openai`, `gemini`, `litellm` —
resolved through the LLM registry by `llm_provider`. **An unrecognised value raises an error
listing the registered provider names.** Adapter modules are imported only when selected, so
an optional SDK is never required for a provider that is not in use.

## MODIFIED - §2.5 Delivery adapters

**Before:** Four implementations selected by a hard-coded `if/elif` on `delivery_platform`,
with the same silent fall-through to the default (Slack).

**After:** Four implementations resolved through the delivery registry by
`delivery_platform`. An unrecognised value raises an error listing the registered names.
A missing credential fails the same way for every adapter, including email, which previously
raised `KeyError` from `from_env` rather than returning a build failure.

## MODIFIED - §2.6 Orchestration

**Before:** `main()` is a linear sequence returning `0` on success and `1` on every handled
failure: no articles fetched, nothing surviving the filter, an adapter that could not be
built, or a `deliver()` returning `False`.

**After:** Unchanged in behaviour, except that adapters are obtained from the factories in
§3.4 and `pipeline.py` no longer contains any adapter name. An unresolvable adapter name is
a configuration error surfaced before fetching, not a fall-through to a default.

## MODIFIED - api-contracts §2 Configuration Schema

**Before:** `delivery_platform` and `llm_provider` rows note that unrecognised values
silently select the default. There is no feed-path key and no source key.

**After:** Adds `source` (string, default `rss`) selecting the source adapter, and a key for
the feed file path. `llm_provider`, `delivery_platform` and `source` all raise on an
unrecognised value rather than falling back.

## REMOVED - §9.3 Open technical question

The entry recording that ADR-0002 describes an architecture that was never built is removed:
ADR-0010 supersedes ADR-0002 and this change implements it. The `api-contracts.md` §3.4
subsection headed "Registration — what does *not* exist" is likewise removed, replaced by the
ADDED §3.4 above.

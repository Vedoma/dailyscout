# Spec delta - CHANGE-0006

## MODIFIED - §2.2 Configuration

**Before:** `source` is a string naming one registered source.

**After:** `source` is a string, or a non-empty list of distinct non-empty strings, each a
registered source name. Validation names the offending entry (`source[1]`); `check` resolves
every listed name.

## MODIFIED - §2.3 Source adapters

**Before:** one source serves a run.

**After:** a list is served by `CombinedSource` (ADR-0015). It fetches each source in list
order with the same configuration and keeps the first occurrence of a story, a story being
the same `link` or the same lower-cased, stripped title. A source that raises is logged at
ERROR naming it and contributes nothing; the others still run. If none contributes, the run
ends as for an empty fetch. The merged articles are scored as one pool, with no per-source
quota.

## MODIFIED - api-contracts §2 Configuration Schema

**Before:** `source` — string.

**After:** `source` — string or list of strings.

## MODIFIED - api-contracts §3.4 Registration

**Before:** `create_source(config)` resolves one name.

**After:** for a list it resolves every name and returns a `CombinedSource`, which is not
itself registered.

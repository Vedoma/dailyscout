# Spec delta - CHANGE-0014

The decision is ADR-0029; this records where it lands in the living spec.

## ADDED - §2.1 CLI; api-contracts §1: `prices suggest`

**After:** `dailyscout prices suggest [--config PATH]` reads LiteLLM's price list and
prints a `prices` block for the configured models, the list's address and the time it
was read, unknown models, differing prices and long-context tiers. Writes nothing; exits
`1` when the list cannot be read or parsed.

## MODIFIED - §6 Cost

**After:** runs still fetch no prices; the command is the only reader of the list, on
request.

## MODIFIED - §8 Third-Party Integrations

**After:** LiteLLM's price list on GitHub, read only by `prices suggest`.

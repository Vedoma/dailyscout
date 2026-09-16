# Spec delta - CHANGE-0003

## ADDED - §2.7 Reporting

A **report** answers "what happened over this period" from stored history. It is distinct
from the digest, which answers "what is new today" and delivers it.

Reporting reads the article store (§4.3) over a caller-supplied window and **fetches
nothing**: no source adapter is constructed and no feed is contacted. It is a pure read —
producing a report leaves stored history byte-identical, so asking a question does not change
the answer to the next one.

Articles are rendered once to **Markdown** by a renderer that is not a delivery adapter
(ADR-0012). Rendering is deterministic: the same articles produce byte-identical output, with
ordering fixed by the store query. Each entry carries its source link (C12).

Output goes to **stdout** by default, so a report pipes into a file or a pager and is
inspectable without a webhook. Sending a report to a chat platform is deliberately not part
of this capability; no delivery adapter is constructed on the report path.

An empty period is a **successful** answer stating that nothing was delivered, not a failure —
"nothing happened" is information, and failing would make an honest result indistinguishable
from a broken run. A window extending past the retention bound reports what is still retained
and says that earlier history was not kept.

## ADDED - §2.1 CLI, `dailyscout report`

| Option | Type | Default | Behaviour |
| --- | --- | --- | --- |
| `--since` | period | `30d` | How far back the report covers |
| `--config` | path string | `None` | Config file to load |

Exit codes follow the existing contract: `0` on success — **including an empty period** — and
`1` when the store cannot be read.

## MODIFIED - §2.1 CLI

**Before:** Group `dailyscout` with two commands.

**After:** Group `dailyscout` with four commands: `run`, `init`, `check` and `report`.

## MODIFIED - api-contracts §1 CLI Contract

**Before:** the contract documents `run` and `init` only.

**After:** adds `check` (configuration validation, no network call) and `report` (period
report from stored history, printed to stdout). Neither constructs a delivery adapter.

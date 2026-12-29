# Spec delta - CHANGE-0018

The decisions are ADR-0034, ADR-0035 and ADR-0036; this records where they land in the
living spec.

## ADDED - §2.6 Orchestration: impact

Marked articles are judged after scoring, up to `impact_max_per_run`; the evidence is
checked by code; outcomes are recorded; what could not be judged is tried again.

## ADDED - §2.6 Orchestration: alerts

What interrupts, the limit over 24 hours, told once, one message when a digest is due at the
same place, and the preview.

## ADDED - §2.6 Orchestration: coverage

The coverage record, the statement that ends a digest, the quiet note, and exit codes with
stakes.

## MODIFIED - §2.1 CLI; api-contracts §1

**After:** `dailyscout impact`; exit code 0 for a quiet run with stakes.

## MODIFIED - §2.2 Configuration; api-contracts §2

**After:** `stakes`, `impact_max_per_run`, `alerts`, `quiet_note`, `delivery_hour`, and
`once-daily` as a `delivery_schedule`.

## MODIFIED - §2.3 Sources; api-contracts §3.4

**After:** `checks()`, one `SourceCheck` per feed, catalog, account or source.

## MODIFIED - §2.4 LLM adapters; api-contracts §3.2

**After:** scoring marks stakes (`NewsArticle.stakes`); `assess_impact`.

## MODIFIED - §2.5 Delivery adapters; api-contracts §3.3

**After:** `Briefing`, `format_briefing`, `supports_briefing`.

## MODIFIED - §2.8 Knowledge base

**After:** `stakes/<slug>.md`; stake-aware `kb ask`; the MCP `impact` tool.

## MODIFIED - §4.3 Article store; api-contracts §3.5; data-model

**After:** schema version 8 and its methods; links are remembered once scored.

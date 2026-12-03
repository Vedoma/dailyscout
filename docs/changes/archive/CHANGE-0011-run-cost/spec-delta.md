# Spec delta - CHANGE-0011

The decision is ADR-0026; this records where it lands in the living spec.

## MODIFIED - §2.2 Configuration; api-contracts §2

**After:** `prices` with `currency` (three letters, default `USD`) and `models` (per million
input and output tokens).

## MODIFIED - §6 Non-functional

**After:** each run, `kb build` and `kb ask` log their cost per model and in total from the
reader's prices; unpriced models are named. NFR-008's measurement exists.

## MODIFIED - §4; data-model; api-contracts §3.5

**After:** schema version 4: the usage ledger; `record_usage` and `usage_between`,
non-abstract.

## MODIFIED - §2.1 CLI; api-contracts §1

**After:** `dailyscout cost [--since]`.

## MODIFIED - the knowledge-base section

**After:** `kb ask` writes only the usage ledger; `kb serve` writes nothing.

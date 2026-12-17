# Spec delta - CHANGE-0017

The decisions are ADR-0031, ADR-0032 and ADR-0033; this records where they land in the
living spec.

## ADDED - §2.8 Knowledge base: kept articles, topics, places and areas

`kb_scope`; kept articles are recorded after a daily digest, never delivered, pruned with
history; extraction adds topics and places; areas are mapped by code; topic and area pages.

## ADDED - §2.8 Knowledge base: research answers and trends

The planning call and its fallback; planned selection with recency and area shares;
figures counted by code; sections and suggestions, each citing; `kb ask --format`;
`kb trends`; the MCP `trends` tool.

## ADDED - §2.3 Sources: feed collections

`feed_collections` reads named collections from package data, alone or with `feed_path`.

## MODIFIED - §2.2 Configuration; api-contracts §2

**After:** `kb_scope`, `kb_ask_plan`, `feed_collections`; `kb_ask_max_articles` defaults
to 30.

## MODIFIED - §2.4 LLM adapters; api-contracts §3.2

**After:** `plan_question`; `extract_mentions` returns topics and places; `answer_question`
returns sections and suggestions.

## MODIFIED - §4.3 Article store; api-contracts §3.5

**After:** schema version 7; `record_kept`.

## MODIFIED - api-contracts §1

**After:** `kb ask --format`, `kb trends`.

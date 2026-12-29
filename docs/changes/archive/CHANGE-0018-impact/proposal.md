# CHANGE-0018: Impact on what the reader has at stake

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-12-25

## Why

The owner wants Daily Scout to inform the reader "both on request, and proactively" when
something may affect their "projects, work, or life" (`docs/product/brief-impact.md`,
2026-12-25). Three decisions design it:

- ADR-0034: the reader declares stakes; marked articles are judged as a direct or possible
  impact, and code checks that the quote is in the article.
- ADR-0035: only a confirmed direct impact interrupts, a few times a day at most; frequent
  runs still give one digest a day.
- ADR-0036: every run records what it checked, a quiet period says so, and
  `dailyscout impact` answers on request.

The scenarios in `impact.feature`, `alerts.feature` and `coverage.feature` were written
first.

## Scope

**In scope**

- Schema 8: impacts, their articles and checks, coverage, and scored links.
- `stakes`, `impact_max_per_run`, `alerts`, `quiet_note`; `delivery_schedule:
  "once-daily"` with `delivery_hour`.
- Marking in the scoring call; `assess_impact` in the four LLM adapters; the quote check.
- `Briefing`, `format_briefing` and `supports_briefing` in the four delivery adapters;
  alerts, impacts in the digest, the coverage statement and the quiet note.
- `SourceAdapter.checks()` in every built-in source.
- `dailyscout impact`; stake pages; stake-aware `kb ask`; the MCP `impact` tool.
- `scripts/eval_impact.py`, documentation and CHANGELOG.

**Explicitly not in scope**

- **A service that stays running,** or any clock but the reader's scheduler (ADR-0035).
- **Reading email, calendars or chats** to find out what is at stake (ADR-0034).
- **Acting on an impact:** Daily Scout reports, and the reader decides.
- **Any claim to be better than another assistant** until a recorded trial supports it.
- **Any change for a reader who sets no stakes** and keeps their schedule.

## Affected spec sections

- `docs/spec/technical-spec.md` §2.1 to §2.6, §2.8, §4.3
- `docs/spec/api-contracts.md` §1, §2, §3.2 to §3.5
- `docs/spec/data-model.md`: schema version 8
- `docs/product/prd.md` §3.6: US-012 is no longer deferred
- `docs/plan/backlog.md`: TASK-110 … TASK-126

## Rollout / risk

**Additive.** Nothing changes until `stakes` or `once-daily` is set. A reader who sets
stakes gets longer scoring prompts, up to 4 more calls a run, a note on quiet days, and
exit code 0 from a run that looked and found nothing. The CHANGELOG says so.

**The risk worth naming** is a wrong judgement: a false alarm costs trust, and a missed
impact costs more. The quote check, the daily limit, near misses that can be read, and the
evaluation answer it in part. None of them proves that the model judged well.

**Privacy.** Stakes go to the configured model provider, and their names appear where
messages are delivered. The guide says so before anything else.

**Reversibility.** Removing `stakes` returns every run to its earlier behaviour. Schema 8 is
not reversible, as no store migration has been.

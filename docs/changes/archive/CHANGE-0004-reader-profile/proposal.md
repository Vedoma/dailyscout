# CHANGE-0004: Articles judged against a reader profile

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-11-27

## Why

The living spec records that relevance is shaped by `user_context` — three free-text
strings that cannot say what to ignore or whom to watch (§2.4) — and that with no context the
scoring prompt is a hard-coded persona: a Polish/European tech-newsletter audience that scores
US-only news down. PRD US-004 asks for articles judged against the reader's own situation;
US-005 asks to know why something was surfaced. ADR-0013 records the design.

This is milestone M3.

## Scope

**In scope**

- A validated `profile` configuration object (ADR-0013).
- `user_context` mapped onto a profile, with a deprecation warning.
- Filtering and summarising prompts that consume the profile; a neutral unconfigured default.
- Selection reasoning shown in period reports.

**Explicitly not in scope**

- **Measuring whether relevance improved.** The brief leaves this open; nothing here claims it.
- **Reasoning in chat digests.** ADR-0013 keeps that a later, opt-in change; delivery
  payloads and their snapshots do not move.
- **Removing `user_context`.** Deprecated here, not removed.
- **Any storage change.** Traceability comes from the profile living in the config file.

## Affected spec sections

- `docs/spec/technical-spec.md` §2.2, §2.4, §2.7
- `docs/spec/api-contracts.md` §2
- `docs/plan/backlog.md` — TASK-020 … TASK-023

## Rollout / risk

**Behaviour change for unconfigured installs.** Their scoring prompt changes from the
Polish/European persona to a neutral one, so their digests will change. Intended, recorded in
the CHANGELOG, and reversible: `config.example.json` carries the old persona as a profile.

**The risk worth naming** is a profile that silently does nothing — a misspelt field, or a
list given as a string. That is why unknown fields inside `profile` are errors rather than
warnings, and why validation runs before any LLM call.

**Reversibility.** Removing `profile` from a config restores general-interest scoring; nothing
is stored, so there is no data to migrate.

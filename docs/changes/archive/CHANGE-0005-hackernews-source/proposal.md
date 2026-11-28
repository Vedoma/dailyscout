# CHANGE-0005: Hacker News as a source

**Status:** Delivered
**Author:** Vedoma | **Date:** 2026-11-28

## Why

The living spec records RSS as the only shipped source (§2.3). Milestone M4 widens what a
digest draws on, and Hacker News is its first deliverable: what technical readers are
discussing is a signal the press feeds miss. ADR-0010's registry makes a new source an
adapter rather than a pipeline change; ADR-0014 records the API, the selection rule and the
two configuration keys.

## Scope

**In scope**

- A built-in `hackernews` source adapter, selected with `"source": "hackernews"` (ADR-0014).
- `hn_min_points` and `hn_max_stories`, validated by the schema and `check`.
- Failures logged and bounded like feed downloads (NFR-001).
- Documentation: configuration reference, `config.example.json`, and the custom-source guide,
  which today teaches readers to write a Hacker News adapter themselves.

**Explicitly not in scope**

- **Combining Hacker News with RSS in one run.** M4's next deliverable, with its own ADR; here
  the selected source is the run's only source.
- **Fetching the linked article's text.** M4's last deliverable; until then a story is judged
  on its title, points and comment count (ADR-0014, Negative consequences).
- **Comments.** Only stories are fetched; the discussion is linked, not read.

## Affected spec sections

- `docs/spec/technical-spec.md` §2.2, §2.3
- `docs/spec/api-contracts.md` §2
- `docs/plan/backlog.md` — TASK-025 … TASK-027

## Rollout / risk

**No change for existing configurations.** `source` still defaults to `rss`; the two new keys
are inert unless Hacker News is selected.

**The risk worth naming** is a silent empty digest: the API changing shape or going away would
look like a quiet day. That is why every failure is logged at ERROR naming Hacker News and the
run exits 1 (`@AC-hn-5`), rather than returning an unexplained empty fetch.

**Reversibility.** Selecting `rss` again restores the previous behaviour; nothing is stored
beyond the delivered articles the store already records.

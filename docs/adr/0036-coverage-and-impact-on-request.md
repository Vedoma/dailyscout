---
status: 'accepted'
date: 2026-12-25
decision-makers: [akei9]
---

# ADR-0036: Accountable Silence — Every Run Records What It Checked, and Impact Is Answered on Request

## Status history

- 2026-12-25 - proposed
- 2026-12-25 - accepted by @akei9 (#583)

## Context

A reader who relies on alerts relies on their absence too. Today Daily Scout's silence says
nothing:

- **A run that finds nothing sends nothing and exits 1**, the same code as a broken
  configuration.
- **A feed that fails is one line in a log** nobody reads. A feed that answers with a page
  that is not a feed yields no articles and no warning.
- **A scoring batch that fails is logged and skipped**, so its articles are gone unjudged.
- **If the scheduler stops, nothing happens at all**, which looks like a quiet week.

ADR-0034 records impacts and near misses, and ADR-0035 sends the ones that matter. This
decides what is said about everything else, and how the reader asks. The scenarios in
`docs/spec/behavior/coverage.feature` (`@AC-coverage-1` … `@AC-coverage-10`) were written
first.

## Decision Drivers

- "Quiet" must never be said when Daily Scout could not look.
- Every figure is counted by code. None is written by a model (ADR-0032).
- A reader on a quiet day should not get more noise than one short message per digest.
- Source adapters are implemented by third parties (ADR-0010).
- Without stakes, runs, messages and exit codes stay as they are.

## Considered Options

1. *Report failures only.* Less noise, but a stopped scheduler and a quiet week still look
   the same. *Rejected.*
2. *A status command the reader runs when in doubt.* It answers only those who already
   doubt. *Rejected* on its own; the record is readable on request as well.
3. *Say what was checked in every digest, and send a short note when a digest is due and
   empty.* A missing message then always means that something is broken. *Chosen.*

## Decision

### 1. What a run records

With `stakes` set, each run stores one coverage record:

| Counted | How |
| --- | --- |
| sources asked, answered and failed, with the names of those that failed | reported by the source adapters (2) |
| articles read, new, and scored | by the pipeline |
| articles that could not be scored | those with no valid score after the scoring call |
| articles marked for a stake, judged, over `impact_max_per_run`, and not judged after a failure | ADR-0034 |
| impacts by level, and near misses | ADR-0034 |

It joins schema version 8, and is pruned after `retention_days`.

### 2. What a source reports

`SourceAdapter` gains a non-abstract `checks()`, returning for the last fetch a list of
`SourceCheck(name, answered, articles, problem)`:

- **`rss`:** one per feed. A feed that raises, or whose answer holds no entry at all, did
  not answer. One with entries but none new did.
- **`papers`:** one per catalog. **`x`:** one per account. **`hackernews`:** one.
- **A combined source** (ADR-0015) joins its parts' checks. A part that raises did not
  answer.
- **An adapter that does not implement it** counts as one source, which answered if its
  fetch returned.

### 3. The coverage statement

Every digest ends with it, and it is what a quiet note says. It covers every run since the
last digest or note:

> *Checked since 24 December, 06:00 UTC: 312 articles from 44 of 46 sources, in 24 runs.
> 3 came close to a stake. Did not answer: Example Agency news, Example Journal.*

- A source is named when it answered in **none** of those runs. At most 5 are named, then
  "and N more" (`@AC-coverage-2`).
- Articles not scored or not judged are stated whenever there are any (`@AC-coverage-5`).
- Near misses are counted, and the statement says how to list them (`@AC-coverage-4`).

An alert carries no coverage statement.

### 4. The quiet note

When a digest is due and there is nothing to deliver, a note is sent in its place
(`@AC-coverage-1`). It says that nothing affected the reader's stakes, then the coverage
statement.

- **It says "quiet" only if Daily Scout looked.** If no source answered, or there were new
  articles and none could be scored, it says instead that Daily Scout **could not check**,
  and why, and the run exits 1 (`@AC-coverage-3`).
- `quiet_note` (default `true`) switches the note off for a quiet period. The "could not
  check" note is always sent.
- On a `daily` schedule every run is due, so it is one note per quiet run. On the others,
  it replaces the empty period of ADR-0025, which sent nothing.

So the reader hears from Daily Scout every period, and **a period without a message means
it did not run**. The guide says so.

### 5. Exit codes

With `stakes` set, a run that looked and found nothing for the reader exits **0**
(`@AC-coverage-6`). It exits 1 when it could not look, could not deliver or could not
record. Without stakes, the codes are unchanged.

### 6. Impact on request

```
dailyscout impact [--stake NAME] [--since 90d] [--near-misses]
                  [--format text|markdown] [--config PATH]
```

It lists the recorded impacts, newest first and grouped by stake. Each has its date, level,
effect, quote and links, with later articles on the same event under it. It ends with the
coverage statement for the window. `--near-misses` lists the articles set aside, each with
its reason. It calls no model and writes nothing (`@AC-coverage-7`).

An ended or removed stake can still be asked about by name. Exits 0 with or without results,
and 1 for a stake that is neither configured nor recorded, naming those that are.

### 7. In the knowledge base and for agents

- **`stakes/<slug>.md`:** `kb build` renders a page per stake with a recorded impact,
  listing them by date with their links, and the index lists the pages
  (`@AC-coverage-8`). No model is called for it.
- **`kb ask`:** when a question contains a stake's name, the planning call (ADR-0032) is
  given that stake's `about` and `depends_on`, and code adds `depends_on` to the search
  terms, with or without a plan (`@AC-coverage-9`).
- **MCP:** a new read-only tool, `impact`, returns what the command prints, as data
  (`@AC-coverage-10`).

## Consequences

### Positive

- "Nothing happened" and "nobody looked" are different messages, and the second is a
  failure.
- A dead feed is noticed within one period instead of never.
- Near misses show the reader where a stake is described too narrowly.
- "What has affected this project" is free to ask.

### Negative

- **A message on days with no news.** One short note per period, which `quiet_note` turns
  off, along with the assurance it gives.
- **It cannot vouch for what a source left out.** A feed that answers but has silently
  stopped publishing counts as answering.
- **Missed coverage is not a missed event.** The statement says what was read, never that
  nothing else exists.
- **An exit code changes for readers who add stakes:** a script that treats 1 as "nothing
  new" must be adapted.

### Neutral

- The statement counts articles and sources, not money. Cost stays with `dailyscout cost`
  (ADR-0026).

## Compliance

- [ ] api-contracts §1: `dailyscout impact`, exit codes; §2: `quiet_note`; §3: `checks()`;
  the MCP tool.
- [ ] data-model: the coverage record.
- [ ] technical-spec: the pipeline, reporting and knowledge-base sections.
- [ ] Enforcement mechanism:
  - a test for each `@AC-coverage-` scenario, offline;
  - a test that no message says "quiet" when every source, or every scoring call, failed;
  - a test that every figure comes from the records, whatever the model answers;
  - a test that a page which is not a feed counts as a source that did not answer;
  - a test that exit codes are unchanged without stakes.
- [ ] `docs/adr/README.md` registry row added

## References

- Brief: `docs/product/brief-impact.md`
- Acceptance scenarios: `docs/spec/behavior/coverage.feature`
- ADR-0034 (stakes and impact) and ADR-0035 (alerts), which this completes
- [ADR-0025](0025-scheduled-delivery.md): the empty period, which the quiet note replaces
- [ADR-0032](0032-research-answers.md): figures counted by code, and the planning call

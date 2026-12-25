---
status: 'accepted'
date: 2026-12-25
decision-makers: [akei9]
---

# ADR-0035: Alerts — Only a Confirmed Direct Impact Interrupts, and Runs May Be Frequent

## Status history

- 2026-12-25 - proposed
- 2026-12-25 - accepted by @akei9 (#581)

## Context

ADR-0034 finds what affects the reader's stakes. This decides when that interrupts them. The
first brief deferred alerting because "significant" had no definition. A confirmed direct
impact on a declared stake is one.

Two facts shape the decision:

- **Daily Scout is not a service** (ADR-0025). It runs when the reader's scheduler starts
  it, so an alert is as prompt as the runs are frequent.
- **Running often does not work well today.** With `delivery_schedule: "daily"`, every run
  delivers a digest, so hourly runs mean hourly digests. And an article scored as irrelevant
  is not remembered: while it stays within `hours_back`, every run pays to score it again.

The scenarios in `docs/spec/behavior/alerts.feature` (`@AC-alert-1` … `@AC-alert-11`) were
written first.

## Decision Drivers

- An alert must be rare enough to be read. A false alarm costs trust that a missed digest
  item does not.
- Nothing is lost: what does not interrupt is in the next digest, and a failed alert is sent
  again.
- The reader's scheduler stays the only clock.
- `DeliveryAdapter` is implemented by third parties (ADR-0010, ADR-0018).
- Existing configurations behave as before.

## Considered Options

1. *Alert on a high relevance score.* No new judgement, but a score says "interesting", not
   "affects you", and any threshold is arbitrary. *Rejected.*
2. *A `watch` command that stays running.* Prompt, but it makes Daily Scout a service.
   *Rejected*, as in ADR-0025.
3. *Alerts from ordinary runs, made cheap enough to run hourly.* *Chosen.*

## Decision

### 1. What interrupts

An alert is sent for an impact that is **direct**, **confirmed** (ADR-0034, 4), does not
repeat an earlier one, and has not been told. Everything else waits for the digest
(`@AC-alert-2`).

One message carries all of a run's alerts. Each gives the stake, the effect, the quote, the
number of articles reporting the event, and their links (`@AC-alert-1`).

### 2. The limit

```json
"alerts": { "max_per_day": 3, "delivery_platform": "slack" }
```

| Field | Values | Default |
| --- | --- | --- |
| `max_per_day` | 0 to 20 impacts in any 24 hours; 0 sends none | `3` |
| `delivery_platform` | a registered delivery adapter | the digest's |

With `stakes` set, alerts are on. An impact over the limit opens the next digest, marked as
direct (`@AC-alert-3`, `@AC-alert-6`). When a run finds more than the limit leaves room for,
those whose event most articles report go first, then the earliest found.

`delivery_platform` lets alerts go to a chat while the digest goes to email
(`@AC-alert-7`). Its credentials come from the environment as today, and are checked before
fetching.

### 3. Told once, never lost

An impact is told **once**, by an alert or by a digest, and the store records which. The
record is written after the message is accepted. So a refused alert stays untold: the next
run sends it, within the limit, and a digest that comes first carries it (`@AC-alert-4`,
`@AC-alert-5`). An alert's articles are recorded as delivered, so no digest repeats them.

If the message was sent but cannot be recorded, the run fails and says the alert may repeat,
as a digest does today.

When the same run delivers a digest to the same destination, the impacts open that digest
and no separate alert is sent, so the reader gets one message, not two (`@AC-alert-11`).
With different destinations both are sent, the alert first, and one failing does not stop
the other.

### 4. One digest a day from frequent runs

`delivery_schedule` gains `"once-daily"`, with `delivery_hour` (0 to 23, UTC, default 0).

It is ADR-0025's schedule with a period of one day. Every run collects what is new and
relevant, and the first run at or after `delivery_hour` delivers the period. A missed run
delays the digest, and nothing is lost. `"daily"` keeps its meaning, a digest from every
run, and stays the default, so no existing configuration changes (`@AC-alert-8`).

The guide's hourly recipe is one cron line and this schedule.

### 5. An article is not scored twice

With `stakes` set, or on the `once-daily` schedule, a run remembers the links it scored as
irrelevant and did not mark for a stake. With each it keeps a fingerprint of what it was
judged by: the profile, the stakes, the model and `min_relevance_score`. While the
fingerprint is the same, those links are not sent to the model again (`@AC-alert-9`). A
changed profile or stake scores them afresh.

The memory is a store table of links, times and fingerprints, pruned after 30 days or
`retention_days`, whichever is less.

### 6. How messages reach a destination

A new value type, `Briefing`, holds what one message says: its title, its impacts, its
articles, and the coverage statement (ADR-0036). `DeliveryAdapter` gains two non-abstract
methods:

- `format_briefing(briefing)`: the payload for an alert, a digest with impacts, or a quiet
  note;
- `supports_briefing()`: `False` by default.

The four built-in adapters implement both, escaping every field (ADR-0019) and naming the
level in words, never by colour or symbol alone (C6). With `stakes` set, an adapter that
does not support briefings fails at start-up, by name, so an impact is never dropped in
silence. Without stakes, `format_message` and `format_period_message` are called as before.

### 7. Preview

`run --dry-run` judges impacts and prints which would be alerts and which would wait. It
sends and records nothing (`@AC-alert-10`).

## Consequences

### Positive

- An interruption always means the same thing: something the reader depends on has changed,
  and here is the sentence that says so.
- Hourly runs give prompt alerts and one digest, and cost about as much as one daily run
  for the same articles.
- Any reader can use `once-daily`, with or without stakes.

### Negative

- **An alert can be up to one run late,** and later still if a source publishes late.
- **The limit can hold back a real alert** on a busy day. It is then first in the digest.
- **A paraphrased quote costs an alert** (ADR-0034): the impact waits for the digest.
- **A single article can raise an alert.** The message says that one article reports it.
- **Frequent runs fetch every feed as often.** The guide recommends no more than hourly,
  out of courtesy to publishers.
- **UTC only,** as in ADR-0025.

### Neutral

- Quiet hours are left to the destination: Slack, Teams, Google Chat and mail clients have
  their own.

## Compliance

- [ ] api-contracts §1: dry-run output; §2: `alerts`, `once-daily`, `delivery_hour`; §3.3:
  `Briefing`, `format_briefing`, `supports_briefing`; §3.5: the store's methods.
- [ ] data-model: scored links, and when each impact was told.
- [ ] technical-spec: the pipeline and delivery sections.
- [ ] Enforcement mechanism:
  - a test for each `@AC-alert-` scenario, offline;
  - a test that only a confirmed, direct, untold impact can produce an alert;
  - a test of 24 hourly runs: one digest, and each article scored once;
  - snapshot tests of an alert on each platform, with hostile text in every field;
  - a test that a third-party adapter without stakes is called exactly as before.
- [ ] `docs/adr/README.md` registry row added

## References

- Brief: `docs/product/brief-impact.md`
- Acceptance scenarios: `docs/spec/behavior/alerts.feature`
- ADR-0034 (stakes and impact), which finds what this sends
- [ADR-0025](0025-scheduled-delivery.md): scheduled delivery, which this extends

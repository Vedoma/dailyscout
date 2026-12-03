---
status: 'accepted'
date: 2026-12-03
decision-makers: [akei9]
---

# ADR-0025: Collecting Every Run, Delivering on a Schedule

## Status history

- 2026-12-03 - proposed by @akei9
- 2026-12-03 - accepted by @akei9 (#324)

## Context

Daily Scout delivers on every run. Each run fetches, scores and keeps the top
`top_n_stories` (10 by default), summarises them, delivers them and records them as
delivered (ADR-0011). Everything else it scored is forgotten. A period report
(ADR-0012) reads only what was delivered.

The accepted brief `docs/product/brief-social-sources.md` asks for the opposite rhythm:
collect continuously, deliver when the reader wants it. Its answer to question 4 makes
the schedule configurable, with daily as the default. Its outcome 2 requires that a
monthly report draws on everything collected in the month, not only on what a digest
delivered. The scenarios in `docs/spec/behavior/scheduled-delivery.feature`
(`@AC-schedule-1` … `@AC-schedule-10`) were written first.

Three facts constrain the design:

- **Daily Scout is not a service.** It runs when the reader's scheduler starts it (cron,
  a CI schedule) and exits. The technical spec states that there is no daemon, and
  nothing in this milestone changes that.
- **A scheduler can miss a run.** A laptop asleep on Monday, or a CI outage, must delay a
  weekly delivery, not skip a week.
- **Delivery is a public contract.** `DeliveryAdapter.format_message(articles)` is
  implemented by third parties (ADR-0010, ADR-0018), so a period heading cannot become a
  required argument.

## Decision Drivers

- An existing configuration behaves exactly as before (`@AC-schedule-1`).
- Nothing collected is lost: not by a missed run, not by a failed delivery, not by a
  digest that holds fewer articles than the period collected.
- Cost per run stays bounded. Collecting more articles means summarising more of them.
- The reader's scheduler stays the only clock: one daily cron entry serves every schedule.

## Considered Options

1. **A separate `collect` command plus `report --deliver`.** The reader schedules two
   commands at two cadences. Rejected: two cron entries to get right, and the delivery
   date lives in the scheduler instead of the configuration an agent writes and
   `dailyscout check` validates.
2. **`run` decides from the configuration whether a delivery is due** (chosen). One daily
   cron entry; every run collects; the run that finds a delivery due also delivers.
3. **A long-running scheduler inside Daily Scout.** Rejected: it makes Daily Scout a
   service, which the brief keeps for a later direction.

## Decision

### Configuration

| Key | Values | Default |
| --- | --- | --- |
| `delivery_schedule` | `"daily"`, `"weekly"` or `"monthly"` | `"daily"` |
| `delivery_weekday` | `"monday"` … `"sunday"`; weekly only | `"monday"` |
| `delivery_day` | 1–28; monthly only, so that every month has it | `1` |
| `collect_max_per_run` | integer ≥ 1; how many relevant articles a collecting run keeps | `30` |

A delivery is **due** at 00:00 UTC of the scheduled day. Times are in UTC only; a
reader's time zone can be added later without changing these keys. `top_n_stories` keeps
its meaning: how many articles one delivery holds. The reference documentation suggests
raising it for weekly and monthly schedules.

### `daily`: unchanged

With `delivery_schedule` absent or `"daily"`, `run` does exactly what it does today,
including what it stores (`@AC-schedule-1`).

### `weekly` and `monthly`: every run collects

1. Fetch, then drop every link already delivered **or collected** (`@AC-schedule-5`).
2. Score as today, keeping at most `collect_max_per_run` articles that reach
   `min_relevance_score`. The adapters' existing top-N cut is given this bound instead of
   `top_n_stories`.
3. Fetch article text when configured, then summarise.
4. Keep them as **collected**, with the time of collection.

A run that fetched nothing new, or kept nothing, still goes on to step 5.

### Then, a delivery if one is due

The **last delivery** is the latest time a delivery was recorded, including an empty
one (below). The **boundary** is the latest scheduled time at or before now. A delivery
is due when there has never been one, or when the last delivery is older than the
boundary. A run a day late therefore still delivers. Because the next boundary is
computed from the calendar, not from the late run, the schedule does not drift
(`@AC-schedule-4`).

When a delivery is due:

1. **What the period holds:** every article collected after the last delivery, and not
   delivered.
2. **What the digest shows:** the `top_n_stories` highest-scored of them. Ties go to the
   earliest collected, then by link.
3. **Delivering.** The digest goes through `format_period_message` (below), titled with
   the schedule and the period, for example *Weekly digest — 24–30 November 2026*
   (`@AC-schedule-3`).
4. **On success,** those articles are recorded as delivered, exactly as a daily run
   records them. The rest stay collected. Every later period starts after this delivery,
   so they never reach a later digest; a period report still includes them
   (`@AC-schedule-6`).
5. **On failure,** nothing is recorded, so the next run delivers the same period plus
   whatever it collected since (`@AC-schedule-7`).
6. **An empty period** is recorded as an empty delivery: it closes the period without a
   message, and the log says the period had nothing to deliver (`@AC-schedule-8`).
   Without this record, the next day's run would find a delivery still due and send a
   one-day digest mid-week.

When none is due, the log says when the next delivery is (`@AC-schedule-2`).

### The first run

There has never been a delivery, so the first run delivers what it collected at once.
That shows the reader that the configuration works. The second delivery follows the
schedule.

### What is kept, and for how long

- **The store gains collected articles:** the fields of a delivered article plus the
  time of collection. They are pruned by `retention_days` like delivered history.
- **Deliveries are still recorded as now.** The knowledge base (ADR-0023) keeps being
  built from delivered articles. Building it from everything collected is a later
  decision, because it changes what ADR-0023's pages claim to cover.

### A period report covers everything collected

`dailyscout report` lists every article delivered or collected in its window, once per
link. The report's header states how many were delivered and how many were collected but
not delivered. Rendering stays a pure function of the articles and the window
(`@AC-report-3`).

### Interfaces

All additions are **non-abstract**, so a third-party store or delivery adapter keeps
working (ADR-0018):

- `ArticleStore`:
  - `record_collection(articles)`, `has_collected(link)`;
  - `collected_since(start)`: the undelivered collected articles after `start`;
  - `collected_between(start, end)`: everything collected in a window, for reports;
  - `last_delivery_at()` and `record_empty_delivery()`;
  - `supports_collection()`: whether the store implements all of the above. It returns
    `False` by default, and a scheduled configuration with such a store fails before
    fetching, naming the store (`@AC-schedule-10`).
- `DeliveryAdapter.format_period_message(articles, title)`: by default it returns
  `format_message(articles)`, so a third-party adapter delivers without the period
  heading. The four built-in adapters use the title in place of their daily heading.

### Checking the configuration

`dailyscout check` validates the new keys. For a weekly or monthly schedule, it shows
the schedule and the date of the next delivery, read from the store when one exists
(`@AC-schedule-9`).

## Consequences

### Positive

- One daily cron entry serves every schedule, and the schedule lives in the
  configuration that agents write and `check` validates.
- A missed run, a failed delivery or a long period loses nothing; the period report sees
  it all.
- An existing configuration, and every third-party adapter, keeps working unchanged.

### Negative

- **Collecting costs more than a daily digest.** Each run summarises up to
  `collect_max_per_run` articles instead of `top_n_stories`. With the defaults, that is
  up to three times the summarising cost. It is bounded and is shown by the cost report
  (ADR-0026).
- **UTC only.** A Monday delivery is due on Sunday evening in the Americas.
- **The knowledge base sees only delivered articles**, as before, so a weekly reader's
  knowledge base grows more slowly than their collection.
- **A store schema change**, migrated in place, as ADR-0023's was.

### Neutral

- A digest's size is still `top_n_stories`. A richer periodic report is the magazine
  direction the brief defers.

## Compliance

- [ ] api-contracts:
  - §2: the four keys;
  - §3.3: `format_period_message`;
  - §3.5: the store methods.
- [ ] data-model: the collected articles and empty deliveries.
- [ ] technical-spec: the pipeline section gains collection and delivery when due; the
      report section gains collected articles.
- [ ] Enforcement mechanism:
  - a test for each `@AC-schedule-` scenario, with an injected clock;
  - schedule arithmetic tested across a missed day, a month end and a year end;
  - a migration test from the current schema.
- [ ] `docs/adr/README.md` registry row added

## References

- `docs/product/brief-social-sources.md`: property 1, outcome 2, answer to question 4
- Acceptance scenarios: `docs/spec/behavior/scheduled-delivery.feature`
- [ADR-0011](0011-article-store.md): the store and what "delivered" means
- [ADR-0012](0012-report-rendering.md): period reports
- [ADR-0018](0018-semver-public-surfaces.md): additive interface changes
- [ADR-0023](0023-knowledge-base-format.md): the knowledge base, built from deliveries
- ADR-0026, proposed alongside: what collecting costs

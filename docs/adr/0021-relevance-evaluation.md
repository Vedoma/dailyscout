---
status: 'accepted'
date: 2026-11-29
decision-makers: [akei9]
---

# ADR-0021: Relevance Is Measured by an Opt-in, Labelled Evaluation

## Status history

- 2026-11-29 - proposed by @akei9
- 2026-11-29 - accepted by @akei9 (#262)

## Context

PRD Objective 3, "tie relevance to the reader", has no KPI target or measurement method
(brief Q1, `[OPEN - REQUIRES INPUT]`). M3 shipped reader profiles (ADR-0013). Tests prove
every profile field reaches the scoring prompt. Nothing shows that a profile makes the
digest more relevant to its reader, so M3's benefit stays a claim. On 2026-11-29 the owner
chose an opt-in evaluation harness over measuring only sensitivity or leaving it unmeasured.

The quality being measured is a property of the model's output. It costs money and differs
between models and runs, so it cannot be a CI test.

## Decision Drivers

- The measure compares a profile with no profile on the same articles, so it isolates what
  the profile adds.
- It uses the real scoring path (`filter_and_categorize`), not a reimplementation.
- Its fixture is small and public: a reviewer can read every label.
- It runs only when someone asks, with their own key and model.

## Considered Options

1. *Sensitivity only*: different profiles give different rankings. Cheap, but it shows
   change, not improvement. *Rejected* by the owner.
2. *Reader feedback in the loop*: ratings on delivered articles. That needs per-reader state,
   which the core does not hold (PRD §2.2). *Rejected.*
3. *A labelled fixture and precision at N*. *Chosen.*

## Decision

**Fixture.** `evals/relevance/`:

- `articles.json`: 30 short, invented news items. They are written for the evaluation and
  name no real company, so the fixture cannot go stale or misstate a real event.
- `profiles.json`: two contrasting profiles, a fintech product lead and a cloud
  infrastructure engineer.
- `labels.json`: for each profile, the ids of the articles relevant to that reader. Some
  articles are relevant to both, some to one, and some to neither.

The labels are a human judgement. They are drafted here and reviewed by the owner before
any result is quoted.

**Measure.** For each profile *P*, `scripts/eval_relevance.py` runs the configured
provider's `filter_and_categorize` over the 30 articles twice, with `min_relevance_score` 0
and `top_n_stories` N (default 5):

- once with no profile, giving the baseline;
- once with *P*.

It reports **precision@N** for each run: the share of the top N that *P*'s labels mark
relevant.

**Target (the KPI).** For **both** profiles, precision@N with the profile is **higher** than
the baseline's precision@N against the same labels, averaged over the runs requested
(`--runs`, default 3). The script prints a Markdown table and exits 0 when the target is
met, 1 when it is not, and 2 on a usage or provider error.

**Where it runs.** By hand, with the same configuration and credentials as `dailyscout run`.
CI runs only the harness logic, against a fake adapter that ranks by keyword overlap. A
real model is never called in CI.

## Consequences

### Positive

- Objective 3 gets a method, a target and a repeatable check per model. A future change to
  the scoring prompt (such as ADR-0019's framing) can be checked against it.
- The fixture doubles as a regression aid when prompts change.

### Negative

- Thirty items and two profiles is a small sample. A pass shows the profile helps on this
  fixture, not in general.
- Labels encode one person's judgement.
- Each run costs about 18 scoring calls with the default batch size (2 profiles × 2 runs ×
  ⌈30 ÷ 5⌉ batches).

### Neutral

- The script is a development tool. It is not part of the installed package or the CLI.

## Compliance

- [ ] PRD Objective 3 and US-004 name the method and the target. The brief's Q1 is answered.
- [ ] `milestones.md` M3's open decision is marked decided.
- [ ] Enforcement mechanism: CI tests of the harness's metric, its exit codes and its
      fixture's integrity (every label names an article, and every profile is valid
      configuration). The result itself is not enforced and is reported when measured.
- [x] `docs/adr/README.md` registry row added

## References

- PRD Objective 3, US-004; brief Q1; #261
- [ADR-0013](0013-reader-profile.md): the profiles being evaluated
- Milestone M3

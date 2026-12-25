---
status: 'accepted'
date: 2026-12-25
decision-makers: [akei9]
---

# ADR-0034: Stakes and Impact — What an Article Means for What the Reader Declared, on Checked Evidence

## Status history

- 2026-12-25 - proposed
- 2026-12-25 - accepted by @akei9 (#579)

## Context

The brief `docs/product/brief-impact.md` asks Daily Scout to say when something affects the
reader's "projects, work, or life". Today it cannot:

- The profile (ADR-0013) says who reads and what interests them. Scoring gives each article
  one number for that reader. Nothing records *what* the reader could lose or gain.
- An article below `min_relevance_score` is forgotten, even if it concerns something a
  project depends on that the profile does not mention.
- The reasoning kept with a score is the model's word. Nothing checks it against the
  article.

The scenarios in `docs/spec/behavior/impact.feature` (`@AC-impact-1` … `@AC-impact-11`)
were written first. ADR-0035 decides what interrupts the reader, and ADR-0036 what is shown
when nothing does.

## Decision Drivers

- A reader who declares no stakes sees no change in output, cost or store.
- Every new article is considered against the stakes, and the cost stays bounded per run.
- An impact is a claim about the world: it carries evidence that code can check (C12).
- Articles are untrusted text (ADR-0019), and an impact can interrupt someone.
- One event reported by ten outlets is one event.

## Considered Options

1. *Put projects in the profile's `interests`.* No new key, but one score cannot say which
   project is affected or how, and an interest is not a dependency. *Rejected.*
2. *Infer what is at stake from email, calendars and chats.* It needs access most readers
   should not give a tool they run from cron, and general assistants already do it.
   *Rejected* (brief, out of scope).
3. *Judge every article against every stake in a separate pass.* It finds the most, and
   doubles the calls a run makes. *Rejected.*
4. *Let the scoring call, which already reads every new article, also mark which stakes an
   article may concern; then judge only the marked ones, with their text.* *Chosen.*

## Decision

### 1. Declaring stakes

A new top-level key, `stakes`: a list, or the path of a JSON file holding that list, so a
configuration can be shared or committed without them.

```json
"stakes": [
  {
    "name": "Clinic app in Germany",
    "about": "A telemedicine app for small clinics, launching in Germany in spring 2027",
    "depends_on": ["EU AI Act high-risk rules", "MDR software classification", "Stripe"],
    "changes_if": ["a new certification duty", "a delayed deadline", "a supplier's price"],
    "until": "2027-06-30"
  }
]
```

| Field | Bound | Meaning |
| --- | --- | --- |
| `name` | required, at most 60 characters, unique ignoring case | What the reader calls it; shown in every message about it |
| `about` | required, at most 300 characters | What it is, in the reader's words |
| `depends_on` | at most 10, each at most 80 characters | Rules, suppliers, places, people or conditions it rests on |
| `changes_if` | at most 10, each at most 80 characters | What would make the reader change the plan |
| `until` | a date | The last day it is watched; without it, until removed |

At most 10 stakes. As with `profile`, an unknown field is an error, reported by
`dailyscout check` and before a run fetches anything (`@AC-impact-7`). After `until`, a
stake is no longer sent to a model, and each run logs that it has ended (`@AC-impact-8`).

A stake is known by its name. Renaming one starts a new history.

### 2. Marking, in the scoring call

With stakes, the scoring prompt lists each stake's number, name, `about` and `depends_on`,
and the tool answer gains `stakes`: the numbers of those the article **may** concern. The
prompt asks for a wide net here, and says that a stake does not change the score. So the
digest's ranking is still the profile's alone.

Numbers outside the list are dropped and logged (ADR-0019). The marks are kept on the
article (`NewsArticle.stakes`), whatever its score, so an article below the threshold is
still judged (`@AC-impact-2`). There are no extra calls.

### 3. Judging the marked articles

A new non-abstract adapter method:

```python
def assess_impact(
    self,
    articles: list[NewsArticle],
    stakes: list[Stake],
    earlier: list[Impact],
    config: dict[str, Any],
) -> list[Impact]
```

- **Which articles:** the marked ones, highest score first, at most `impact_max_per_run`
  (default 20). The rest are counted as not judged (ADR-0036).
- **What the model reads:** each article's title, source, description and text. The text is
  the feed's, or the page's when `fetch_article_text` is on (ADR-0017).
- **Which model:** `model_summarize`, else `model`, in batches of `batch_size`.
- **What it answers:** a list of impacts, each one *event* on one *stake*:

| Field | Bound | Meaning |
| --- | --- | --- |
| `stake` | a listed number | What is affected |
| `level` | `direct` or `possible` | See below |
| `effect` | at most 300 characters | How the stake is affected, in one sentence |
| `articles` | numbers of this batch, at least one | Every article reporting the event |
| `quote` | 20 to 300 characters | A sentence copied from one of them |
| `repeats` | the number of an earlier impact, or null | Set when this adds nothing to it |

For each marked article with no impact, it also answers why, in at most 200 characters.

The levels are defined in the prompt:

- **direct:** the article reports something that has happened or been decided, and that
  changes whether, when, how or at what cost the stake can go ahead;
- **possible:** it would do so if something the article leaves open came true;
- anything else is no impact, and is set aside with its reason. These are the near misses.

`earlier` holds the impacts recorded for the same stakes in the last 30 days, newest first,
at most 20, including those found by earlier batches of the same run. That is how one event
stays one impact across articles, batches and days (`@AC-impact-5`, `@AC-impact-6`).

The four built-in adapters implement the method with a forced tool call. With an adapter
that does not, a configuration with stakes fails at start-up, naming the adapter, as
`delivery_schedule` does for a store (ADR-0025).

### 4. Checking the evidence

Code, not the model, decides what counts:

- **The quote must be in the text** the model was given for one of the impact's articles,
  compared ignoring case, whitespace and typographic quotes and dashes.
- **A quote that is not found lowers the impact by one level** and is never shown. A direct
  impact becomes `possible` and is shown as *unconfirmed* (`@AC-impact-4`). A possible one is
  set aside.
- A stake, article or earlier number that was not given, a level outside the two, or a text
  outside its bound drops that impact, with a log line. The others stand.

An article in a batch whose call failed, or whose answer was unusable, is not judged. It is
counted, and marked for judging again by the next run (`@AC-impact-11`).

### 5. What is stored

Schema version 8, migrated in place:

| Table | Holds |
| --- | --- |
| `impacts` | when, stake name, level, whether confirmed, effect, quote, the earlier impact it repeats, and when and how the reader was told |
| `impact_articles` | per impact, each article's link, title, source and date |
| `impact_checks` | per marked article: the link, the stakes marked, the outcome (impact, set aside with its reason, or not yet judged) and, until it is judged, the article itself |

They are pruned after `retention_days`. `ArticleStore` gains the matching methods,
non-abstract. A store without them makes `stakes` fail at start-up. With no stakes, nothing
is written to these tables (`@AC-impact-9`).

### 6. What is shown

Impacts open the digest, grouped by stake, direct before possible. Each shows its effect,
the quote, and every article with its link. An article shown there is not repeated below and
does not count towards `top_n_stories`. ADR-0035 defines how delivery adapters receive them.

## Consequences

### Positive

- "Relevant" becomes "affects this, in this way, because the article says so", and the
  reader can check it in one click.
- Something outside the reader's stated interests is caught when a project depends on it.
- Marking costs no extra calls.

### Negative

- **Every scoring batch is longer** by the stakes, about 100 tokens for a typical one. Ten
  at their full length add about 3,000 tokens to each batch.
- **Judging adds calls:** up to 4 a run with the defaults. Both show in the usage ledger
  (ADR-0026).
- **Marking works from a title and a snippet.** An effect visible only deep in an article
  can be missed. The evaluation measures it.
- **The quote proves what the article says, not that it is true** or that the effect
  follows. The number of articles reporting an event is shown for that reason.
- **A strict quote check loses some real impacts** to a model that paraphrases. They are
  lowered, not dropped, so a direct one is still shown.
- **Stakes are private and leave the machine:** they go to the configured model provider,
  and their names appear where messages are delivered. The guide says so first, and a local
  model through LiteLLM avoids the former.
- **A hostile article shares a batch with others.** It cannot invent a stake, an article or
  a quote, but its text could still sway the model's judgement of its neighbours. ADR-0019's
  framing lowers that risk and does not remove it.

### Neutral

- An impact is recorded as judged at the time. Changing a stake does not re-judge history.

## Compliance

- [ ] api-contracts §2: `stakes`, `impact_max_per_run`; §3: `assess_impact`, the store's
  methods and `NewsArticle.stakes`.
- [ ] data-model: schema version 8.
- [ ] technical-spec: marking, judging, checking and storing impacts.
- [ ] Enforcement mechanism:
  - a test for each `@AC-impact-` scenario, offline;
  - a test that no impact is confirmed without its quote in the article's text;
  - a test that prompts, calls and store are unchanged without stakes;
  - a migration test from schema 7;
  - `scripts/eval_impact.py`: ADR-0021's method on invented, labelled stakes and articles,
    reporting missed impacts and false alarms per model. It runs by hand, never in CI.
- [ ] `docs/adr/README.md` registry row added

## References

- Brief: `docs/product/brief-impact.md`
- Acceptance scenarios: `docs/spec/behavior/impact.feature`
- [ADR-0013](0013-reader-profile.md): the reader profile, which stakes sit beside
- [ADR-0019](0019-untrusted-source-content.md): untrusted content
- [ADR-0021](0021-relevance-evaluation.md): the evaluation method

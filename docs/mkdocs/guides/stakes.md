# Stakes and alerts

A digest tells you what is interesting. A **stake** tells Daily Scout what you could lose or
gain: a project, a plan, a supplier or a move that the news can affect. Every run then checks
each new article against your stakes and tells you when one is affected, how, and which
sentence of which article says so. When nothing is, it says what it checked, so that silence
means something.

<figure class="ds-figure" markdown="span">
  [![You describe a stake. Every new article is marked for the stakes it may concern, judged, and its quote checked by code. A direct impact is an alert, a possible one opens the next digest, a near miss is counted, and every digest says what was checked](../assets/diagrams/stakes.svg#only-light)](../assets/diagrams/stakes.svg)
  [![You describe a stake. Every new article is marked for the stakes it may concern, judged, and its quote checked by code. A direct impact is an alert, a possible one opens the next digest, a near miss is counted, and every digest says what was checked](../assets/diagrams/stakes-dark.svg#only-dark)](../assets/diagrams/stakes-dark.svg)
</figure>

## 1. Describe what you have at stake

A stake is not a topic. A topic says what to read about; a stake says what of yours the news
could change. The difference decides whether Daily Scout can tell you anything useful:

| A topic | A stake |
| --- | --- |
| Medical software rules | Our clinic app launches in Germany next spring and needs to be certified first |
| Mortgage rates | We are buying a flat in September, with a mortgage |
| Parcel carriers | Our online bakery ships fresh bread with one carrier |

Topics belong in your [reader profile](../reference/configuration.md#reader-profile). Add
stakes to `config.json`:

```json
{
  "stakes": [
    {
      "name": "Clinic app",
      "about": "A video-consultation app for small clinics, launching in Germany in spring 2027",
      "depends_on": ["rules for medical software", "our payment provider", "health-data hosting rules"],
      "changes_if": ["a new certification duty", "a changed deadline", "a supplier's price"],
      "until": "2027-06-30"
    }
  ]
}
```

| Field | What to write |
| --- | --- |
| `name` | What you call it. It appears in every message about it. Required and unique, at most 60 characters |
| `about` | What it is, in a sentence: what, where and when. Required, at most 300 characters |
| `depends_on` | Rules, suppliers, places, people or conditions it rests on. Name your suppliers by name. At most 10, each at most 80 characters |
| `changes_if` | What would make you change the plan. At most 10, each at most 80 characters |
| `until` | The last day it matters, such as `2027-06-30`. After it, the stake is no longer watched |

You can declare up to 10. Start with one or two: a stake described precisely is worth more
than five vague ones.

**To keep stakes out of a shared or committed configuration,** put the list in a file of its
own and name it: `"stakes": "/etc/dailyscout/stakes.json"`.

`dailyscout check` names every mistake and lists what is watched:

```
Stakes watched: 1.
  Clinic app, until 2027-06-30
Alerts: at most 3 in 24 hours, to slack.
```

## 2. See what it would say

```bash
dailyscout run --dry-run
```

A dry run judges the news of the last day against your stakes and prints what it would send
now, and what would wait. It sends and records nothing:

```
[dry-run] 2 impact(s) on your stakes:
  [direct] Clinic app: The app needs a certificate before clinics may use it.
  [possible] Clinic app: Health data may have to stay in the country.
[dry-run] 1 direct impact(s) would be sent now, as an alert to slack.
  Clinic app: The app needs a certificate before clinics may use it.
[dry-run] 1 impact(s) would wait for the next digest.
[dry-run] Checked: 164 new articles from 69 of 70 sources, in 1 run. Did not answer: Example News.
```

## 3. Run every hour, get one digest a day

Daily Scout looks when your scheduler starts it, so an alert is as prompt as your runs are
frequent. Run it every hour and ask for one digest a day:

```json
{
  "delivery_schedule": "once-daily",
  "delivery_hour": 7
}
```

```cron
5 * * * * cd /opt/dailyscout && .venv/bin/dailyscout run --config config.json >> /var/log/dailyscout.log 2>&1
```

Runs in between collect what is new and send an alert when they must. The first run at or
after `delivery_hour` (UTC) sends one digest of everything since the last. A missed run delays
it and loses nothing. Do not run more often than hourly, out of courtesy to the publishers
whose feeds you read. On a weekly or monthly schedule, alerts come from the daily runs in the
same way.

With the default `daily` schedule every run sends a digest, and what affects your stakes opens
it, so there is nothing left to alert you to.

## 4. What interrupts you, and what waits

| What was found | What you get |
| --- | --- |
| **Direct impact:** something has happened or been decided that changes whether, when, how or at what cost your plan can go ahead, and its quote is in the article | An alert, at once |
| **Possible impact:** it would, if something the article leaves open came true, such as a proposal being adopted | It opens your next digest |
| **Unconfirmed:** the sentence the model gave as evidence is not in the article | It opens your next digest, marked *unconfirmed*, without the sentence |
| **Near miss:** the article seemed to concern a stake and changes nothing for it | It is counted, and you can list it |

One event is told once, however many outlets report it, and the message says how many do. An
alert your platform refuses is sent again by the next run, or opens the next digest if that
comes first.

**The limit.** At most three impacts interrupt you in any 24 hours. The most reported go
first, and the rest open your next digest, or follow once there is room again. Change it, turn
alerts off with `0`, or send them somewhere other than the digest:

```json
{
  "delivery_platform": "email",
  "alerts": { "max_per_day": 2, "delivery_platform": "slack" }
}
```

For quiet hours, use your chat or mail client's own.

## 5. What silence means

Every digest ends with what was checked since the last one:

> Checked since 29 December, 07:00 UTC: 312 new articles from 44 of 46 sources, in 24 runs. 3
> came close to a stake; to read them: dailyscout impact --near-misses. Did not answer: Example
> News, Example Journal.

- **A quiet day** brings a short note, *Daily Scout: nothing new*, with the same statement.
- **A day it could not look** brings *Daily Scout could not check*, and why: no source answered,
  or your model scored nothing, or it judged nothing that may concern a stake. It never says that all is quiet when it did not look.
- **So a missing message means that Daily Scout did not run.** Check your scheduler.

If you do not want the note on quiet days, set `"quiet_note": false`. You then no longer notice
when your scheduler stops. A source that is named again and again has probably moved: find its
new address with [`dailyscout discover`](../reference/cli.md#dailyscout-discover).

With stakes, `dailyscout run` exits `0` when it looked and found nothing for you, and `1` when it
could not look, could not send or could not record.

## 6. Ask what has affected a stake

```bash
dailyscout impact --stake "Clinic app" --since 6m
dailyscout impact --near-misses
```

[`dailyscout impact`](../reference/cli.md#dailyscout-impact) lists everything recorded, with
quotes and links. It calls no model, so it is free. **Read the near misses in the first weeks.**
Each gives the reason it was set aside, and they show you where a stake is described too
narrowly: if one should have reached you, add what it is about to `depends_on` or `changes_if`.
Too many false alarms mean that `about` is too broad.

The [knowledge base](knowledge-base.md) gets a page per stake, a question to `kb ask` can name
one, and your own assistant can ask over
[MCP](knowledge-base.md#from-another-agent-or-editor-mcp).

## What it costs

- **Marking** is part of scoring, so it adds no calls. Your stakes add about 100 tokens each to
  every scoring call.
- **Judging** adds calls to your summarising model for the marked articles only: up to 4 a run
  with the default `impact_max_per_run` of 20 and `batch_size` of 5.
- **Looking often** costs little more than looking once, because an article found irrelevant is
  not scored again until your profile, stakes, scoring model or `min_relevance_score` change.

Set your [prices](../reference/configuration.md#cost) and `dailyscout cost` shows what it comes
to.

## What leaves your machine

- **Your model provider** receives your stakes with every scoring and judging call, and with a
  `kb ask` question that names one. For plans that must not leave, use a local model
  [through LiteLLM](../reference/configuration.md#llm-provider-examples).
- **Your chat or mail** shows a stake's name, how it is affected, and the quote. Pick a
  destination whose readers may know.
- **The log** of a run names no stake except one that has ended. With stakes set, `--verbose` does not
  log requests to your model.
- **The store** keeps the names of your stakes and what affected them, never `about`,
  `depends_on` or `changes_if`.

## What to expect, and what not to

- **It knows only what your sources publish.** The statement says what was read, never that
  nothing else happened. A source that answers but has stopped publishing counts as answering.
- **The quote proves what the article says,** not that it is true, or that the effect follows.
  Open the article before you act.
- **It can miss things.** Marking works from an article's title and description, so an effect
  mentioned only deep in the text can pass unseen. Turn on
  [article text](../reference/configuration.md#article-text) so that at least judging reads the
  whole page.
- **How well it judges depends on your model.** To measure yours, run
  [`scripts/eval_impact.py`](https://github.com/Vedoma/dailyscout/tree/main/evals/impact) from a
  checkout. It has not been run on any model yet, so there is no figure to quote.
- **Changing a stake does not judge old news again.**

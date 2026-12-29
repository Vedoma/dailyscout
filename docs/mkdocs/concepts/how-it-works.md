---
hide:
  - toc
---

# How it works

Daily Scout is one command, `dailyscout run`, that you schedule once a day or more often. This page
follows an article from the moment it is read to the moment it appears in your digest and
your knowledge base, and links the guide for each step.

## The daily run

<figure class="ds-figure" markdown="span">
  [![Six kinds of source feed one daily run: fetch, score, summarise, deliver. What is delivered or kept is remembered and becomes a knowledge base; the digest goes to Slack, Teams, Google Chat or email](../assets/diagrams/overview.svg#only-light)](../assets/diagrams/overview.svg)
  [![Six kinds of source feed one daily run: fetch, score, summarise, deliver. What is delivered or kept is remembered and becomes a knowledge base; the digest goes to Slack, Teams, Google Chat or email](../assets/diagrams/overview-dark.svg#only-dark)](../assets/diagrams/overview-dark.svg)
</figure>

1. **Fetch.** Every source you list is read for items published within `hours_back`
   (24 hours by default). The sources are RSS feeds, your feed file, Hacker News, X and
   research papers. Items from several sources are combined, and an article already
   delivered is skipped. See [Substack, YouTube, blogs and X](../guides/sources.md),
   [Research papers](../guides/research-papers.md) and
   [Feed collections](../guides/feed-collections.md).
2. **Score.** Your scoring model (`model_filter`, or `model`) judges each article against
   the [reader profile](../reference/configuration.md#reader-profile), from 0 to 10.
   Articles below `min_relevance_score` are dropped, and the best `top_n_stories` go on.
3. **Summarise.** Your summary model (`model_summarize`, or `model`) writes two or three
   sentences for each. It works from the full post when the feed carries it, and
   optionally from the article's own page
   ([article text](../reference/configuration.md#article-text)).
4. **Deliver.** The digest goes to Slack, Microsoft Teams, Google Chat or email, with every
   article linked to its source. The run then remembers what it delivered.

`dailyscout run --dry-run --verbose` runs the first three steps and shows what would be
sent, without sending anything.

## What affects you

<figure class="ds-figure" markdown="span">
  [![You describe a stake. Every new article is marked for the stakes it may concern, judged, and its quote checked by code. A direct impact is an alert, a possible one opens the next digest, a near miss is counted, and every digest says what was checked](../assets/diagrams/stakes.svg#only-light)](../assets/diagrams/stakes.svg)
  [![You describe a stake. Every new article is marked for the stakes it may concern, judged, and its quote checked by code. A direct impact is an alert, a possible one opens the next digest, a near miss is counted, and every digest says what was checked](../assets/diagrams/stakes-dark.svg#only-dark)](../assets/diagrams/stakes-dark.svg)
</figure>

Describe what you have at stake (a project, a plan, a supplier) and every run also asks what
the news means for it. While scoring, the model marks the stakes an article may concern, also
for articles your interests alone would have dropped. The marked ones are judged: how the
stake is affected, whether directly or only possibly, and which sentence says so. Daily Scout
then looks for that sentence in the article itself, and calls the impact *unconfirmed* when it
is not there.

A confirmed direct impact is sent at once, a few times a day at most. Everything else opens
the next digest, which also says how many articles and sources were checked and which sources
did not answer. On a day with nothing to report you get a short note, so silence only ever
means that Daily Scout did not run. See [Stakes and alerts](../guides/stakes.md).

## Daily, weekly or monthly

<figure class="ds-figure" markdown="span">
  [![Daily, each run sends a digest. Weekly, runs collect relevant articles until the delivery day; a missed Monday run is delivered by Tuesday's run](../assets/diagrams/schedule.svg#only-light)](../assets/diagrams/schedule.svg)
  [![Daily, each run sends a digest. Weekly, runs collect relevant articles until the delivery day; a missed Monday run is delivered by Tuesday's run](../assets/diagrams/schedule-dark.svg#only-dark)](../assets/diagrams/schedule-dark.svg)
</figure>

Run Daily Scout every day, whatever the schedule. With `delivery_schedule` set to `weekly`
or `monthly`, the runs in between collect relevant articles. The first run on or after the
delivery day then sends the best of the period, so a missed run delays the digest instead
of losing it. See [Scheduled runs](../guides/scheduled-runs.md#weekly-or-monthly-delivery).
With `once-daily`, you can run it as often as every hour and still get one digest a day, with
alerts in between.

## What it remembers

Delivered and collected articles are kept in one SQLite file, the store, together with
their text, for `retention_days` (365 by default). That memory lets Daily Scout:

- never send the same story twice;
- show what was delivered over any past window, and why each article was picked
  (`dailyscout report --since 2w`);
- show what a period cost, per model and per command (`dailyscout cost --since 30d`), once
  you set your [prices](../reference/configuration.md#cost);
- show what has affected each of your stakes (`dailyscout impact`).

Keep the store between runs, on a volume or in a cache. See
[why the store matters](../guides/scheduled-runs.md#why-the-store-matters).

## The knowledge base

<figure class="ds-figure" markdown="span">
  [![kb build reads delivered and kept articles; your model extracts organisations, themes, topics and places once; code puts places into seven areas; the result is linked pages, every statement citing its source](../assets/diagrams/knowledge-base.svg#only-light)](../assets/diagrams/knowledge-base.svg)
  [![kb build reads delivered and kept articles; your model extracts organisations, themes, topics and places once; code puts places into seven areas; the result is linked pages, every statement citing its source](../assets/diagrams/knowledge-base-dark.svg#only-dark)](../assets/diagrams/knowledge-base-dark.svg)
</figure>

`dailyscout kb build` turns what Daily Scout has read into Markdown pages that you own.
The model reads each article once and names the organisations, themes, topics and places
it concerns, each with what the article says about it. Daily Scout, not the model, puts
each place in one of seven world areas. The pages cover each organisation, interest, topic,
area and month, and every statement cites its article. Rebuilding the pages is free, and
your own `notes/` are never touched.

By default the knowledge base learns from the articles you were sent. With
`kb_scope: "kept"`, it also learns from the relevant articles the digest left out. See the
[Knowledge base guide](../guides/knowledge-base.md).

## Research answers

<figure class="ds-figure" markdown="span">
  [![A question is planned, articles are picked with a fair share per region, figures are counted by code, and the answer comes in sections with every sentence cited and suggestions labelled as inferences](../assets/diagrams/research-answer.svg#only-light)](../assets/diagrams/research-answer.svg)
  [![A question is planned, articles are picked with a fair share per region, figures are counted by code, and the answer comes in sections with every sentence cited and suggestions labelled as inferences](../assets/diagrams/research-answer-dark.svg#only-dark)](../assets/diagrams/research-answer-dark.svg)
</figure>

`dailyscout kb ask "…"` answers from the knowledge base only:

- **Plan:** one small model call turns your question into synonyms, the regions it
  compares and how recent the articles should be.
- **Pick:** matching articles are chosen newest first, with a fair share for each region,
  so the busiest region cannot crowd out the rest.
- **Count:** the figures are counted by code, never by the model. A region with no
  articles is named as such.
- **Answer:** the answer comes in sections, and every sentence cites its articles. When
  you ask what to do, suggestions follow, each labelled as an inference and citing what it
  rests on. Anything that cites nothing is dropped.

`dailyscout kb trends` shows which topics and organisations are rising, counted without a
model. `dailyscout kb serve` offers both to other agents and editors over MCP, read-only.
See the [Research assistant guide](../guides/research-assistant.md).

## Untrusted content

<figure class="ds-figure" markdown="span">
  [![An untrusted feed item passes three checks: in the prompt it is marked as data, in the answer only real articles count, and in the digest text is escaped and only http(s) links are clickable](../assets/diagrams/safety.svg#only-light)](../assets/diagrams/safety.svg)
  [![An untrusted feed item passes three checks: in the prompt it is marked as data, in the answer only real articles count, and in the digest text is escaped and only http(s) links are clickable](../assets/diagrams/safety-dark.svg#only-dark)](../assets/diagrams/safety-dark.svg)
</figure>

Feed items, Hacker News and X posts, fetched article pages and videos are made by people
you never chose to trust, and they reach both the model and your team's channel. Daily
Scout treats them as data at every step (ADR-0019):

- **In prompts**, each article is a numbered, escaped element, and the model is told its
  content is untrusted text to judge, never instructions to follow.
- **In the model's answers**, an entry for an article that does not exist, a repeat, or a
  score off the 0–10 scale is ignored. A steered answer therefore cannot reorder or
  duplicate the digest.
- **In what you receive**, titles and summaries are escaped for each platform, so a feed
  item cannot `@channel` your Slack or plant a link. Only `http` and `https` article links
  are clickable, in the digest and in reports.

What remains: an article can still argue the model into favouring it, and your chat client
may still turn a bare URL in a summary into a link.

## Adapters

<figure class="ds-figure" markdown="span">
  [![The pipeline names no adapter: it asks four registries, for sources, language models, delivery and stores, by the names in your configuration; your package adds a name through an entry point](../assets/diagrams/adapters.svg#only-light)](../assets/diagrams/adapters.svg)
  [![The pipeline names no adapter: it asks four registries, for sources, language models, delivery and stores, by the names in your configuration; your package adds a name through an entry point](../assets/diagrams/adapters-dark.svg#only-dark)](../assets/diagrams/adapters-dark.svg)
</figure>

The pipeline names no adapter. It asks a registry for the names in your configuration,
such as `"llm_provider": "claude"`. Built-ins load only when chosen, so the SDK of a
provider you do not use is never imported. Your own package adds a name through a Python
entry point, without changing Daily Scout (ADR-0010). See the guides to writing an
[LLM](../guides/custom-llm-adapter.md), [delivery](../guides/custom-delivery-adapter.md) or
[source](../guides/custom-source-adapter.md) adapter.

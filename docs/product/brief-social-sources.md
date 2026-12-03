# Product Brief — Direction After M6: Scouting the Feeds

**Version:** 0.2 | **Date:** 2026-12-03 | **Author:** Vedoma
**Status:** Accepted direction (2026-12-03); all questions resolved
**Parent:** [`brief.md`](./brief.md), whose value proposition this continues

> **Scope (constitution C11).** This covers the Apache 2.0 core only: one configuration,
> self-hosted, set up from the command line or by the reader's own agent. Anything that
> needs accounts, hosting or a graphical interface is outside this repository.
>
> **Status.** The owner accepted this direction on 2026-12-03 together with the answers to
> questions 1–6 below. It frames a problem and a direction; designs are decided in ADRs
> and the work is planned as milestones. Inferences are marked `[INFERRED - CONFIRM]`.

## Problem Statement

The people the reader follows for their market publish on **X, Substack and YouTube**, and
on company and personal blogs, not only in the news feeds and Hacker News that Daily Scout
reads. To keep up, the reader has to open
those apps, and they are built to hold attention: a search for one competitor's
announcement turns into half an hour of feed. The cost is not the information but the
distraction around it.

The reader does not want another feed. They want someone to go through those sources for
them, keep what matters to their market, and hand it over at a time they choose: weekly or
monthly, as a report on competitors and themes, with the full post one click away when
they want to check it.

Four facts about today's Daily Scout stand in the way:

- **It cannot read X, Substack or YouTube as such.** A Substack publication and a YouTube
  channel both have RSS feeds, which Daily Scout can already read. But they carry
  YouTube's titles and descriptions only, and Substack's paid posts are cut short. X has
  no feed at all.
- **It stores only what it delivers.** Each run keeps its top `top_n_stories` and forgets
  the rest. A monthly report can only describe what a daily digest already sent, so the
  reader cannot stop the daily digest and still get a full monthly picture.
- **It never stores full text** (ADR-0017). A post is short and is the thing the reader
  wants to read, so a summary and a link are not enough.
- **Its cost is invisible.** Token use is logged per run (ADR-0020), but nothing turns it
  into money, per run or per month. Paid sources such as the X API would add a second
  cost with no model behind it.

## Target User

- **First, a single person** who watches a market — the owner is the first user. They use
  an AI agent day to day and expect that agent to install and configure Daily Scout for
  them, so setup instructions are written for the agent as much as for the person.
- **Second, a small team** sharing one configuration, as in the parent brief. Nothing in
  this direction is designed for teams first.

`[INFERRED - CONFIRM]` The person does not want to read the configuration file; they want
to tell their agent "follow these accounts, these newsletters and these channels about my
market", and have the agent get it right with Daily Scout's validation as its check.

## Value Proposition

> For **someone who follows their market on social platforms but loses time to them**,
> Daily Scout reads the accounts, newsletters and channels they name, keeps what matters
> to their interests and competitors, and delivers it **on their schedule** as a report
> they can read in minutes, with every post's full text and link kept. Unlike opening the
> apps, nothing competes for their attention; unlike a platform's own AI summary, it
> covers all their sources in one place, cites everything, and they own the result.

Four properties would carry that claim, each offered for review:

- **Collect continuously, deliver on a schedule.** Daily collection, with the report weekly
  or monthly; a daily digest becomes optional.
- **The original stays available.** Every reported item links the original and keeps its
  full text, so checking it never means opening the app.
- **The cost is known.** Every run reports what it cost in money, model and paid source
  separately, and a monthly figure can be predicted from configuration.
- **Only allowed access.** Every source is read through its owner's official API or feed,
  under its terms, and nothing scrapes a page. The one exception is opt-in: a reader may
  give Daily Scout their own Substack login to read the paid posts they subscribe to.

## Success Outcomes

| # | Outcome | Measurable Signal |
| --- | --- | --- |
| 1 | The reader stops opening the apps for market news | `[INFERRED - CONFIRM]` After a month of use, the owner reports they no longer check X, Substack or YouTube for their market; a self-report, not a measurement |
| 2 | Nothing important is lost between reports | A monthly report draws on everything collected in the month that passed the profile, not only what a daily digest delivered; checked by tests |
| 3 | Every item can be checked | 100% of reported items link the original and keep its full text, within a stated size bound; checked by tests over generated output |
| 4 | Cost is visible | Every run logs its cost in money per model and per paid source, and a monthly total; checked by tests against a price table |
| 5 | An agent can set it up | An agent following the setup guide, with no other help, produces a configuration that passes `dailyscout check` and a dry run for X, Substack, YouTube and blog sources |

No dates are set. Outcomes 2–5 are testable. Outcome 1 is the one that matters and can only
be judged by the owner using it.

## Explicit Out-of-Scope

- **LinkedIn, Facebook and Instagram.** None offers a feed or search API open to this use.
  The Instagram Graph API's Business Discovery could read competitors' business accounts,
  and may be revisited later. Scraping any of them is excluded in the core. A third
  party can still ship a source plugin of their own (ADR-0010).
- **Automating Grok, or any consumer chatbot, as a free data source.** It is not an API,
  and its terms do not allow it.
- **Talking to Daily Scout in a chat app** (Slack, Telegram, WhatsApp), and Daily Scout
  taking actions. These are a later direction, and need a long-running service the tool
  does not have.
- **A magazine-style interactive report.** It is a later direction, built on the reports
  this one produces.
- **A graphical setup interface.** Setup is through the agent and the command line.
- **Teams first.** Shared configurations keep working, but nothing is designed for them
  here.

## Open Questions

| # | Question | Owner | Due Date |
| --- | --- | --- | --- |
| — | None open. | — | — |

### Resolved

| Question | Decision | Date |
| --- | --- | --- |
| 1. How to read X | The official API, pay-per-use (about $0.005 a post read), with the reader's own key and a monthly spending cap. Not Grok's `x_search`: same price per post plus tokens, and the model picks the posts | 2026-12-03 |
| 2. How much of a YouTube video | Both: title and description from the channel's feed by default; optionally a Gemini model watches the video, with the model and a bound on minutes per run set in configuration | 2026-12-03 |
| 3. Substack's paid posts | Both: the free preview by default; a reader who configures their own Substack login gets their paid posts in full | 2026-12-03 |
| 4. Which reports, how often | Configurable. Daily is the default, so nothing changes for an existing configuration; weekly and monthly are options | 2026-12-03 |
| 5. How long to keep full text | One year | 2026-12-03 |
| 6. Order of the sources | Substack and YouTube first, then X. Blogs matter too: any site with a feed, found from the site's own address | 2026-12-03 |

## What comes next

The direction is accepted:

1. Write the acceptance scenarios (C10).
2. Decide the designs in ADRs: collecting continuously and delivering on a schedule,
   including what is stored and for how long; the cost of a run; Substack, YouTube and
   blogs; and X.
3. Plan the work as milestones: M7, collection, schedules and cost, which every source then
   feeds; M8, Substack, YouTube and blogs; M9, X.

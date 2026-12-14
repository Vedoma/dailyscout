## Features

- **Sources** — 24 bundled RSS feeds, your own feed file, Hacker News and X, combined in one run with duplicates removed. Substack newsletters, YouTube channels and blogs go in your feed file, and `dailyscout discover` finds their feeds ([guide](guides/sources.md)). Research papers are read by discipline from arXiv, HAL and preprint servers ([guide](guides/research-papers.md))
- **Scoring for your reader** — describe who is reading in a [`profile`](reference/configuration.md#reader-profile) and articles are judged against that situation
- **Summaries from the article itself** — from the full post when the feed carries it, and optionally from the article's own page rather than the feed's teaser; paid Substack posts with your own login, and YouTube videos watched by a Gemini model if you switch it on
- **Daily, weekly or monthly** — with a [`delivery_schedule`](reference/configuration.md#delivery-schedule), daily runs collect and the delivery day sends the period's best; a missed run delays the digest instead of losing it ([guide](guides/scheduled-runs.md#weekly-or-monthly-delivery))
- **No repeats** — delivered articles are remembered locally, so a later run never sends the same story twice; their text is kept for a year, and `dailyscout report --with-text` shows it
- **Period reports** — `dailyscout report --since 2w` shows what was delivered over a past window, and why each article was selected
- **A knowledge base you own** — `dailyscout kb build` turns delivered history into linked Markdown pages per organisation, interest and month, every statement citing its article; `dailyscout kb ask` answers questions from it, and `dailyscout kb serve` offers it to other agents over MCP ([guide](guides/knowledge-base.md))
- **Multiple LLM providers** — Claude, OpenAI, Gemini, or 100+ via LiteLLM, with a cheap model for scoring and a strong one for summaries if you like
- **Multiple delivery platforms** — Slack, Microsoft Teams, Google Chat, Email
- **Visible cost** — every run logs its model calls and tokens per model and, with your own [`prices`](reference/configuration.md#cost), what it cost; `dailyscout cost` shows any past period
- **Extensible** — add custom adapters for new LLMs, delivery platforms, or data sources from your own package

## Quick start

```bash
# Install
uv sync

# Or let your AI agent set it up: see "Set up with your agent"

# Scaffold config
dailyscout init

# Edit config.json with your LLM provider and delivery platform

# Run a dry run (no delivery)
dailyscout run --dry-run --verbose

# Run for real
dailyscout run
```

See the [Quickstart guide](getting-started/quickstart.md) for a detailed walkthrough, or ask your AI agent to follow [Set up Daily Scout with your agent](guides/agent-setup.md).

## Architecture

```
RSS feeds, Hacker News or X → Fetch → Filter & Score (LLM) → Summarise (LLM) → Deliver
```

The pipeline is built on an adapter pattern:

- **Source adapters** fetch articles (RSS, Hacker News, X; extensible through your own package)
- **LLM adapters** score and summarise articles (Claude, OpenAI, Gemini, LiteLLM)
- **Delivery adapters** format and send the digest (Slack, Teams, Google Chat, Email)

## Untrusted content

Feed items, Hacker News and X posts, fetched article pages and videos are made by people
you never chose to trust, and they reach both the model and your team's channel. Daily Scout treats them as
data at every step (ADR-0019):

- **In prompts**, each article is a numbered, escaped element, and the model is told its
  content is untrusted text to judge, never instructions to follow.
- **In the model's answers**, an entry for an article that does not exist, a repeat, or a
  score off the 0–10 scale is ignored, so a steered answer cannot reorder or duplicate the
  digest.
- **In what you receive**, titles and summaries are escaped for each platform, so a feed
  item cannot `@channel` your Slack or plant a link, and only `http`/`https` article links
  are clickable — in the digest and in reports.

What remains: an article can still argue the model into favouring it, and a bare URL in a
summary may still be auto-linked by your chat client.

## License

Apache 2.0 — see [LICENSE](https://github.com/Vedoma/dailyscout/blob/main/LICENSE).

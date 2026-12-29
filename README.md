<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/mkdocs/assets/images/banner-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/mkdocs/assets/images/banner.svg">
    <img src="https://raw.githubusercontent.com/Vedoma/dailyscout/main/docs/mkdocs/assets/images/banner.png" alt="DailyScout — Reads ahead. Reports back." width="600">
  </picture>
</p>

<p align="center">
  <strong>A self-hosted scout for the field you follow.</strong><br>
  It reads the sources you choose, judges every article for you, reports back daily,
  weekly or monthly, and builds a knowledge base you can question. Every claim links to
  its source.
</p>

<p align="center">
  <a href="https://github.com/Vedoma/dailyscout/actions/workflows/ci.yml"><img src="https://github.com/Vedoma/dailyscout/actions/workflows/ci.yml/badge.svg?branch=develop" alt="CI"></a>
  <a href="https://pypi.org/project/dailyscout/"><img src="https://img.shields.io/pypi/v/dailyscout" alt="PyPI"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="Python 3.11+">
  <img src="https://img.shields.io/github/license/Vedoma/dailyscout" alt="Apache 2.0">
  <a href="https://scorecard.dev/viewer/?uri=github.com/Vedoma/dailyscout"><img src="https://api.scorecard.dev/projects/github.com/Vedoma/dailyscout/badge" alt="OpenSSF Scorecard"></a>
</p>

<p align="center">
  <a href="https://vedoma.github.io/dailyscout/"><strong>Documentation</strong></a> ·
  <a href="docs/mkdocs/getting-started/quickstart.md">Quickstart</a> ·
  <a href="docs/mkdocs/concepts/how-it-works.md">How it works</a> ·
  <a href="docs/mkdocs/guides/research-assistant.md">Research assistant</a>
</p>

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/mkdocs/assets/diagrams/overview-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/mkdocs/assets/diagrams/overview.svg">
  <img src="https://raw.githubusercontent.com/Vedoma/dailyscout/main/docs/mkdocs/assets/diagrams/overview.svg" alt="How Daily Scout works: six kinds of source feed one daily run that fetches, scores, summarises and delivers. What it delivers and keeps is remembered and becomes a knowledge base; the digest goes to Slack, Teams, Google Chat or email." width="100%">
</picture>

Daily Scout is one command, run once a day. It reads your sources and asks the model you
choose to score each article for the reader you describe. It summarises the best and sends
them to your team, each linked to its source. Everything it delivers, and every relevant
article it keeps, is remembered. Nothing is sent twice, and the knowledge base grows.

## What you get

| What | How |
| --- | --- |
| **Reads widely** | RSS feeds, including checked collections for health AI, health regulation and veterinary medicine. Also Substack newsletters, YouTube channels, blogs, Hacker News, X and research papers from arXiv, bioRxiv, medRxiv and more. [Sources](docs/mkdocs/guides/sources.md) |
| **Judges for your reader** | Describe who is reading: role, sector, region, interests, what to ignore. Scoring and summaries use Claude, OpenAI, Gemini, or one of 100+ models through LiteLLM. [Reader profile](docs/mkdocs/reference/configuration.md#reader-profile) |
| **Reports back** | Short summaries in Slack, Microsoft Teams, Google Chat or email: once a day, weekly or monthly. A missed run delays the digest instead of losing it. [Scheduled runs](docs/mkdocs/guides/scheduled-runs.md) |
| **Tells you what affects you** | Say what you have at stake: a project, a plan, a supplier. You are alerted when the news directly affects it, with the sentence that says so, and every digest says what was checked. [Stakes and alerts](docs/mkdocs/guides/stakes.md) |
| **Builds a knowledge base** | Linked Markdown pages per organisation, interest, topic, world area and month, every statement citing its article. Plain files that you own. [Knowledge base](docs/mkdocs/guides/knowledge-base.md) |
| **Answers your questions** | `kb ask` answers in sections, with figures it counted and suggestions labelled as inferences. `kb trends` shows what is rising. Other agents can use both over MCP. [Research assistant](docs/mkdocs/guides/research-assistant.md) |
| **Safe, and open about cost** | Feed text is data, never instructions, and output is escaped for each platform. Each run logs its model calls and tokens, and with your prices, its cost. [Untrusted content](docs/mkdocs/concepts/how-it-works.md#untrusted-content) |

## Know when it concerns you

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/mkdocs/assets/diagrams/stakes-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/mkdocs/assets/diagrams/stakes.svg">
  <img src="https://raw.githubusercontent.com/Vedoma/dailyscout/main/docs/mkdocs/assets/diagrams/stakes.svg" alt="How news that affects your stakes reaches you: every new article is marked for the stakes it may concern, judged, and its quote checked by code. A direct impact is an alert, a possible one opens the next digest, a near miss is counted, and every digest says what was checked." width="100%">
</picture>

A topic is something to read about; a stake is something of yours that the news can change.
Declare one, run Daily Scout every hour, and you get one digest a day and an alert when
something directly affects it. When nothing does, it says what it checked, and when it could
not look, it says that instead. The [stakes guide](docs/mkdocs/guides/stakes.md) sets it up
from start to finish.

## Ask what it has read

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/mkdocs/assets/diagrams/research-answer-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/mkdocs/assets/diagrams/research-answer.svg">
  <img src="https://raw.githubusercontent.com/Vedoma/dailyscout/main/docs/mkdocs/assets/diagrams/research-answer.svg" alt="How a research answer is made: the question is planned, articles are picked with a fair share per region, figures are counted by code, and the answer comes in sections with every sentence cited and suggestions labelled as inferences." width="100%">
</picture>

```bash
dailyscout kb build
dailyscout kb ask "Which direction is AI in healthcare taking in different regions, and what can I apply in Europe?"
dailyscout kb trends --since 30d
```

The answer rests only on what Daily Scout has read, and it names the regions it found
nothing about. The [research assistant guide](docs/mkdocs/guides/research-assistant.md)
sets it up for a field from start to finish.

## Quick start

```bash
uv tool install dailyscout           # or: pip install dailyscout
dailyscout init                      # writes a starter config.json
export ANTHROPIC_API_KEY=sk-ant-...  # your model's key
export SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
dailyscout check                     # validates the config, lists what it needs
dailyscout run --dry-run --verbose   # shows what would be sent; sends nothing
dailyscout run                       # fetch, score, summarise, deliver
```

Then run it once a day from cron, a systemd timer, Docker or GitHub Actions, even with a
weekly or monthly schedule, or every hour if you want alerts.

- **Other models:** name the extra when you install, as in
  `uv tool install "dailyscout[openai]"`. The extras are `openai`, `gemini` and `litellm`,
  plus `fulltext` for article text and `mcp` for the MCP server.
- **Docker:** `ghcr.io/vedoma/dailyscout`, with the store on a volume; see
  [Docker deployment](docs/mkdocs/guides/docker-deployment.md).
- **Using an AI agent?** Ask it to follow
  [Set up Daily Scout with your agent](docs/mkdocs/guides/agent-setup.md). It interviews
  you, writes and checks the configuration, keeps secrets out of files, and shows a dry run
  before anything is delivered.

Secrets are only ever read from the environment. Every other key, from the reader profile
to the delivery schedule and your prices, is in the
[configuration reference](docs/mkdocs/reference/configuration.md).

## Documentation

The full documentation is at
[vedoma.github.io/dailyscout](https://vedoma.github.io/dailyscout/).

| Start here | Guides | Extend it |
| --- | --- | --- |
| [Quickstart](docs/mkdocs/getting-started/quickstart.md) | [Substack, YouTube, blogs and X](docs/mkdocs/guides/sources.md) | [LLM adapter](docs/mkdocs/guides/custom-llm-adapter.md) |
| [How it works](docs/mkdocs/concepts/how-it-works.md) | [Research papers](docs/mkdocs/guides/research-papers.md) | [Delivery adapter](docs/mkdocs/guides/custom-delivery-adapter.md) |
| [Stakes and alerts](docs/mkdocs/guides/stakes.md) | [Feed collections](docs/mkdocs/guides/feed-collections.md) | [Source adapter](docs/mkdocs/guides/custom-source-adapter.md) |
| [Configuration](docs/mkdocs/reference/configuration.md) | [Scheduled runs](docs/mkdocs/guides/scheduled-runs.md) | [Decision records](docs/adr/README.md) |
| [CLI reference](docs/mkdocs/reference/cli.md) | [Knowledge base](docs/mkdocs/guides/knowledge-base.md) | [Specification](docs/spec/) |
| [Set up with your agent](docs/mkdocs/guides/agent-setup.md) | [Research assistant](docs/mkdocs/guides/research-assistant.md) | [Contributing](CONTRIBUTING.md) |
| [Docker deployment](docs/mkdocs/guides/docker-deployment.md) | | |

## Development

```bash
git clone https://github.com/Vedoma/dailyscout.git && cd dailyscout
uv sync --all-extras                # a virtualenv with every optional provider
uv run pytest tests/                # tests
uv run ruff check src/              # lint
uv run ruff format src/             # format
uv run mypy src/dailyscout/         # type-check
node scripts/spec-lint.mjs          # check the specification
python3 docs/diagrams/build.py      # redraw the documentation's diagrams
```

The work is spec-driven: behaviour is specified in [`docs/spec/`](docs/spec/) before it is
built. Models, delivery targets, sources and stores are adapters, found through entry
points, so you can add your own from a package of yours without changing the pipeline
(ADR-0010). See [CONTRIBUTING.md](./CONTRIBUTING.md).

## License

Apache 2.0, see [LICENSE](./LICENSE).

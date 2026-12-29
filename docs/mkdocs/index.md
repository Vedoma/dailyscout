---
hide:
  - navigation
  - toc
---

# Daily Scout { .ds-sr-only }

<p class="ds-eyebrow">What it does</p>

## Your field, read for you

<div class="grid cards" markdown>

-   :material-rss:{ .lg .middle } **Reads widely**

    ---

    RSS feeds and checked collections for health AI, health regulation and veterinary
    medicine, Substack newsletters, YouTube channels, blogs, Hacker News, X and research
    papers. They are combined in one run, with duplicates removed.

    [:octicons-arrow-right-24: Sources](guides/sources.md) ·
    [Papers](guides/research-papers.md) ·
    [Collections](guides/feed-collections.md)

-   :material-target-account:{ .lg .middle } **Judges for your reader**

    ---

    Describe who is reading in a profile: role, sector, region, interests and what to
    ignore. The model you choose scores every article for that reader. It can be Claude,
    OpenAI, Gemini, or one of 100+ others through LiteLLM.

    [:octicons-arrow-right-24: Reader profile](reference/configuration.md#reader-profile)

-   :material-send:{ .lg .middle } **Reports back**

    ---

    Short summaries in Slack, Teams, Google Chat or email: daily, weekly or monthly. It
    never sends the same story twice, and a missed run delays the digest instead of
    losing it.

    [:octicons-arrow-right-24: Scheduled runs](guides/scheduled-runs.md)

-   :material-bell-ring-outline:{ .lg .middle } **Tells you what affects you**

    ---

    Say what you have at stake: a project, a plan, a supplier. Daily Scout alerts you when
    the news directly affects it, with the sentence that says so, and every digest says what
    was checked, so you can rely on its silence.

    [:octicons-arrow-right-24: Stakes and alerts](guides/stakes.md)

-   :material-book-open-page-variant:{ .lg .middle } **Remembers, and answers questions**

    ---

    What it reads becomes linked Markdown pages that you own, every statement citing its
    article. `kb ask` answers from them in sections, with figures it counted itself, and
    `kb trends` shows what is rising. Other agents can ask too, over MCP.

    [:octicons-arrow-right-24: Knowledge base](guides/knowledge-base.md) ·
    [Research assistant](guides/research-assistant.md)

-   :material-shield-check-outline:{ .lg .middle } **Safe, and open about cost**

    ---

    Text from feeds is treated as data, never as instructions. Every run logs its model
    calls and tokens, and with your prices, what it cost.

    [:octicons-arrow-right-24: Untrusted content](concepts/how-it-works.md#untrusted-content)

</div>

<p class="ds-eyebrow">How it works</p>

## One run a day

<figure class="ds-figure" markdown="span">
  [![How Daily Scout works: sources feed a daily run that fetches, scores, summarises and delivers; what it delivers and keeps is remembered and becomes a knowledge base](assets/diagrams/overview.svg#only-light)](assets/diagrams/overview.svg)
  [![How Daily Scout works: sources feed a daily run that fetches, scores, summarises and delivers; what it delivers and keeps is remembered and becomes a knowledge base](assets/diagrams/overview-dark.svg#only-dark)](assets/diagrams/overview-dark.svg)
</figure>

Daily Scout is one command that you schedule. Each run reads your sources from the last
day, and your model scores each article for the reader you described. The best are
summarised and delivered, each linked to its source. Everything it delivers, and every
relevant article it keeps, is remembered: nothing repeats, and the knowledge base grows.
[How it works](concepts/how-it-works.md) explains each step.

<p class="ds-eyebrow">Ask what it has read</p>

## Answers that show their sources

<figure class="ds-figure" markdown="span">
  [![How a research answer is made: plan the question, pick articles with a fair share per region, count the figures, then answer in sections with every sentence cited](assets/diagrams/research-answer.svg#only-light)](assets/diagrams/research-answer.svg)
  [![How a research answer is made: plan the question, pick articles with a fair share per region, count the figures, then answer in sections with every sentence cited](assets/diagrams/research-answer-dark.svg#only-dark)](assets/diagrams/research-answer-dark.svg)
</figure>

Ask in your own words, for example *"Which direction is AI in healthcare taking in
different regions, and what can I apply in Europe?"* The answer rests only on what Daily
Scout has read, and it says which regions it found nothing about. The
[research assistant guide](guides/research-assistant.md) sets it up for a field from start
to finish.

<p class="ds-eyebrow">Quick start</p>

## Running in five minutes

=== "uv"

    ```bash
    uv tool install dailyscout
    dailyscout init                      # writes a starter config.json
    export ANTHROPIC_API_KEY=sk-ant-...  # your model's key
    export SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
    dailyscout check                     # validates it, lists what it needs
    dailyscout run --dry-run --verbose   # shows what would be sent; sends nothing
    ```

=== "pip"

    ```bash
    pip install dailyscout
    dailyscout init
    dailyscout check
    dailyscout run --dry-run --verbose
    ```

=== "Docker"

    ```bash
    docker run --rm \
      -e ANTHROPIC_API_KEY -e SLACK_WEBHOOK_URL \
      -v ./config.json:/app/config.json:ro \
      -v dailyscout-data:/data \
      ghcr.io/vedoma/dailyscout:latest
    ```

=== "Your AI agent"

    Ask your agent to follow [Set up Daily Scout with your agent](guides/agent-setup.md).
    It asks what you follow, writes and checks the configuration, keeps your secrets out
    of files, and shows you a dry run before anything is delivered.

Other models, delivery platforms and optional features are covered in the
[Quickstart](getting-started/quickstart.md) and the
[configuration reference](reference/configuration.md).

<p class="ds-eyebrow">Open source</p>

## Yours to run and extend

Daily Scout runs on your machine, your server or GitHub Actions, and keeps its memory in
one SQLite file. Models, delivery targets, sources and stores are adapters. Add your own
from a package of yours, without changing Daily Scout:
[LLM](guides/custom-llm-adapter.md), [delivery](guides/custom-delivery-adapter.md) or
[source](guides/custom-source-adapter.md).

Apache 2.0, see the
[LICENSE](https://github.com/Vedoma/dailyscout/blob/main/LICENSE).

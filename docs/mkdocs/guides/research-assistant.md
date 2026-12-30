# Research assistant

Daily Scout can follow a field for months and answer questions about it: what is gaining
ground, how regions differ, and what you could apply where you work. It reads widely every
day, keeps what each article is about and where it happens, counts what is rising, and
answers with findings that cite their sources and suggestions that say what they rest on.

This guide sets it up for two example fields, **veterinary medicine and pet health** and
**AI in healthcare under European regulation**, and ends with the questions it answers.
Every step works the same for any field.

## 1. Read widely

Pick sources for your field. Bundled [feed collections](feed-collections.md) save you
finding and checking feeds; [research papers](research-papers.md) add preprints by
discipline.

```json
{
  "source": ["rss", "papers"],
  "feed_collections": ["health-ai", "health-regulation", "veterinary"],
  "papers": { "disciplines": ["medicine", "ai"], "max_per_run": 60 },
  "hours_back": 48
}
```

Add your own feeds with `feed_path` as well; both are read.

## 2. Say what you follow

Scoring judges every article against your profile, so describe the reader:

```json
{
  "profile": {
    "role": "Consultant advising veterinary and digital-health companies",
    "sector": "Animal and human health",
    "region": "Europe",
    "interests": [
      "companion animal health",
      "veterinary diagnostics and treatments",
      "AI in clinical care",
      "health regulation in the EU"
    ],
    "ignore": ["celebrity pet stories", "stock tips"],
    "watch": ["European Medicines Agency", "Zoetis", "Mars Petcare"]
  },
  "top_n_stories": 8,
  "min_relevance_score": 6
}
```

Each interest becomes a theme page, and organisations on `watch` get a page from their first
mention.

## 3. Let the knowledge base learn from everything relevant

```json
{ "kb_scope": "kept", "collect_max_per_run": 40 }
```

Your digest still holds your best eight stories a day. With `kept`, the other relevant
articles a run scored, up to 40, are kept for the knowledge base too, unsummarised and never
delivered. A field's knowledge base then grows by everything judged relevant, not by a
sample of it.

## 4. Run, then build

Schedule both, after one another:

```cron
0 7 * * * cd /opt/dailyscout && .venv/bin/dailyscout run && .venv/bin/dailyscout kb build
```

Each build extracts the new articles once: the organisations, topics and places each
concerns, with one sentence on each. Daily Scout puts every place in a world area. The
pages under `knowledge-base/` (`topics/`, `areas/`, `organisations/`, `themes/`) are yours
to read in any Markdown editor.

## 5. Ask

After a few weeks, ask in your own words:

```bash
dailyscout kb ask "What are the current trends in veterinary medicine? What is gaining popularity in pet health care?"

dailyscout kb ask "Which direction is AI in healthcare taking in different regions, and which of these developments can I apply in Europe, given the regulation?"
```

What happens, in short (the [knowledge base guide](knowledge-base.md#asking-it-a-question)
has the detail):

<figure class="ds-figure" markdown="span">
  [![A question is planned, articles are picked with a fair share per region, figures are counted by code, and the answer comes in sections with every sentence cited and suggestions labelled as inferences](../assets/diagrams/research-answer.svg#only-light)](../assets/diagrams/research-answer.svg)
  [![A question is planned, articles are picked with a fair share per region, figures are counted by code, and the answer comes in sections with every sentence cited and suggestions labelled as inferences](../assets/diagrams/research-answer-dark.svg#only-dark)](../assets/diagrams/research-answer-dark.svg)
</figure>

- One small call **plans the search**: synonyms and related terms (*companion animals*,
  *canine*, *feline*), the regions the question compares, how recent the articles should be
  (*current* might mean the last year), and whether you ask what to do.
- Daily Scout **picks the articles**: recent ones first, and each region asked about gets its
  share, so the busiest region cannot crowd out the rest.
- Daily Scout **counts what the answer rests on**, and shows it: *Based on 27 articles read
  2026-09-20 to 2026-12-16: Europe 11, North America 9, Asia-Pacific 7.* A region with no
  articles is named as such, not filled in.
- The model **answers in sections**, one per region when you compare regions, every sentence
  citing its articles. Asked what to apply, it adds **suggestions**: each built on the
  articles it cites, including what they say about the rules in Europe.

Keep an answer with `--format markdown > notes/ai-in-health-2026-12.md`; the build never
touches `notes/`.

## 6. See what is rising

```bash
dailyscout kb trends --about "pet health"
dailyscout kb trends --area Europe --since 30d
```

Counted from the store, with no model: each topic and organisation, how many articles named
it in the last window and in the one before, and its latest articles. Use it to spot what to
ask about.

## 7. Ask from your own assistant

`dailyscout kb serve` offers `search`, `read_page`, `trends`, `impact` and `ask` to any MCP
client, such as Claude Desktop or Claude Code, so you can hold a conversation over your knowledge
base with your own assistant. See [MCP](knowledge-base.md#from-another-agent-or-editor-mcp).

## What it costs, and how to bound it

| Step | Cost | Bounded by |
| --- | --- | --- |
| A run | Scoring every new article, summaries for the digest | `hours_back`, `papers.max_per_run`, `top_n_stories` |
| Keeping | Nothing more at run time | `collect_max_per_run` |
| A build | One extraction per new article, kept or delivered | `kb_max_articles_per_build` |
| A question | One small planning call and one answer | `kb_ask_plan`, `kb_ask_max_articles` |
| Trends, pages, `search` | Nothing | — |

`dailyscout cost --since 30d` shows what each command cost, at your prices.

## What to expect, and what not to

- **Answers are as good as the reading behind them.** The figures tell you how much that is.
  Thin coverage of a region is stated, not hidden.
- **Suggestions are inferences, not advice.** Each is labelled as Daily Scout's inference
  from the articles it cites: never legal, medical or veterinary advice. Read the sources
  before acting on one.
- **Every claim links its source.** A sentence or suggestion the model could not tie to an
  article you can open is dropped.
- **A link is not proof.** Daily Scout checks that each sentence cites an article, not that the
  article says it, so open the source before you rely on a sentence. To measure how well your
  model cites, run
  [`scripts/eval_citations.py`](https://github.com/Vedoma/dailyscout/tree/main/evals/citations)
  from a checkout. It has not been run on any model yet, so there is no figure to quote.
- **Names, not meanings.** Topics are the model's words, so *telemedicine* and *telehealth*
  are counted apart.
- **One question, one answer.** For a conversation, connect your assistant over MCP.
- **It needs time.** Trends compare two windows; a knowledge base a week old has little to
  compare.

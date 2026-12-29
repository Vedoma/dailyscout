# Knowledge base

After a few weeks of digests, Daily Scout has read hundreds of articles. The knowledge
base organises them into plain Markdown pages that you own: one per organisation that keeps
coming up, one per interest in your profile, one per topic, one per world area, and one per
month. Every statement on every page links the article it came from.

You can also [ask it questions](#asking-it-a-question) and see
[what is rising](#what-is-rising-trends), from the command line or from another agent or
editor over [MCP](#from-another-agent-or-editor-mcp), and get answers that cite the articles
they come from.

It is built from what Daily Scout has already read. It fetches nothing, and it does not
change your digests. To use it as a research assistant for a field, follow the
[research assistant guide](research-assistant.md).

## Building it

```bash
dailyscout kb build
```

Run it after `dailyscout run` has delivered at least once. It takes `--config PATH` and
`--verbose`, like `run`.

A build has two steps:

1. **Extract.** Every delivered article that has not been extracted yet is sent to your
   scoring model (`model_filter`, or `model`), once. From the article's stored title,
   summary and reason for selection, the model names the organisations it concerns, up to
   five **topics** it is about (a technology, a treatment, a rule…) and up to five
   **places** it concerns (countries, the European Union, or worldwide), each with one
   sentence on what the article says, and the profile `interests` it matches. Daily Scout,
   not the model, puts each place in one of seven world areas. The answers are kept in the
   article store.
2. **Write.** Every page is written from what the store holds. No model is called in this
   step, so it costs nothing, and the same history always produces the same files.

With nothing delivered yet, the build says so and writes nothing.

<figure class="ds-figure" markdown="span">
  [![kb build reads delivered and kept articles; your model extracts organisations, themes, topics and places once; code puts places into seven areas; the result is linked pages, every statement citing its source](../assets/diagrams/knowledge-base.svg#only-light)](../assets/diagrams/knowledge-base.svg)
  [![kb build reads delivered and kept articles; your model extracts organisations, themes, topics and places once; code puts places into seven areas; the result is linked pages, every statement citing its source](../assets/diagrams/knowledge-base-dark.svg#only-dark)](../assets/diagrams/knowledge-base-dark.svg)
</figure>

### Learning from more than the digest

A digest holds your best few stories of the day; a run judges many more relevant. Set
`"kb_scope": "kept"` and each daily run keeps the relevant articles its digest had no room
for, up to `collect_max_per_run` (default 30), for the knowledge base alone:

- They are never summarised or delivered, so they cost nothing beyond the scoring already
  done. The digest is the same articles as without the setting.
- The next build extracts them with the delivered ones, from their headline, the feed's
  snippet and the reason they were judged relevant. Pages and answers cite them as *read*
  rather than *delivered*.
- They are pruned with the rest of your history after `retention_days`; what the knowledge
  base cites stays.

With a weekly or monthly `delivery_schedule`, every run already collects its relevant
articles, and `kept` lets the knowledge base learn from all of them.

## Scheduling it

`dailyscout run` never builds the knowledge base; schedule `kb build` yourself, after the
run. With cron:

```cron
0 7 * * * cd /opt/dailyscout && .venv/bin/dailyscout run --config config.json && .venv/bin/dailyscout kb build --config config.json
```

The build needs the same model credentials as `run`. It needs no delivery credentials.

## What you get

The pages are written beside the store file, in a `knowledge-base` directory, unless you set
`kb_path`:

```
knowledge-base/
├── index.md                 every page, with article counts
├── organisations/acme.md    what each article said about Acme, newest first
├── themes/payments.md       the articles matched to your interest "payments"
├── topics/telemedicine.md   what each article said about a topic
├── areas/europe.md          an area's places, and what each article said happens there
├── stakes/clinic-app.md      what has affected something you have at stake
├── timeline/2026-11.md      November's articles, linked to the pages that cite them
├── changelog.md             what each build created and changed, and why
├── notes/                   yours
└── .dailyscout-kb.json      the files the build owns
```

An organisation page looks like this:

```markdown
# Acme

Organisation · 3 articles · [Index](../index.md)

- Acme raised prices for its business plan.
  — [Acme raises prices](https://example.com/acme), Wire, delivered 2026-11-02
- Acme hired a new chief risk officer.
  — [Acme reshuffles](https://example.com/acme-cro), Wire, delivered 2026-10-05
```

- **An organisation gets a page** once `kb_min_mentions` delivered articles (default 3)
  mention it, or as soon as one does if it is on your profile's `watch` list. Names are
  matched ignoring case.
- **An interest gets a page** once one article matches it. Without `profile.interests`, there
  are no theme pages.
- **A topic gets a page** once `kb_min_mentions` articles name it, ignoring case and spacing.
- **An area gets a page** once one article concerns a place in it: Europe, North America,
  Latin America and the Caribbean, Asia-Pacific, Middle East and North Africa, Sub-Saharan
  Africa, or Worldwide.
- **The change log** lists, for each build, the pages it created and the pages it added to,
  with the articles responsible.

Any Markdown editor or viewer opens the pages, and a folder of linked Markdown files works
as an Obsidian vault as it is.

## Asking it a question

```bash
dailyscout kb ask "Which AI developments in healthcare could I apply in Europe?"
```

```
Europe
Hospitals in Germany are piloting AI triage in emergency departments. [1]
The EU AI Act classes most clinical AI as high-risk from August 2027. [2]

Asia-Pacific
Japan approved two AI imaging tools for reimbursement. [3]

Suggestions (Daily Scout's inference from the cited articles, not statements made by them):
- Start with triage pilots, which German hospitals already run under EU rules. [1, 2]

Based on 3 articles read 2026-11-20 to 2026-12-15: Europe 2, Asia-Pacific 1.

Sources:
[1] Klinikum pilots AI triage — Health Tech World, delivered 2026-12-15 (Europe)
    https://example.com/triage
[2] What the AI Act means for clinics — ICT&health, read 2026-12-02 (Europe)
    https://example.com/ai-act
[3] PMDA approves imaging AI — HealthTechAsia, delivered 2026-11-20 (Asia-Pacific)
    https://example.com/pmda
```

Build the knowledge base first: asking reads what `kb build` has extracted. It takes
`--config PATH`, `--verbose` and `--format markdown`, which prints the same answer as
Markdown to keep in your notes.

1. **Daily Scout plans the search**, with one small call to your scoring model
   (`model_filter`, or `model`). It turns the question into search terms (synonyms, related
   terms, names of rules and bodies, in English and in the question's language), the world
   areas the question asks about, how recent the articles should be, and whether you are
   asking what to do. A question about *pet health* then also finds *companion animals* and
   *canine vaccines*. If this call fails, the question's own words are used.
2. **Daily Scout picks the articles**, without a model. An organisation the question names
   brings in all its articles; the rest are ranked by the words they share with the question
   and, at half weight, the plan's terms. When the question implies recency, recent articles
   come first; when it compares areas, each area gets its share, so the busiest cannot crowd
   out the rest. At most `kb_ask_max_articles` (default 30) are picked.
3. **Daily Scout counts what the answer rests on**: how many articles, when they were read,
   how many concern each area, and which areas the question named have none. You see these
   figures, and the model is given them; it cannot change them.
4. **The model answers from those articles alone**, in one call to your summarising model
   (`model_summarize`, or `model`), in sections, one per area when you compare areas. When
   you ask what to do, it adds up to five **suggestions**, each built on the articles it
   cites, including what they say about rules where you want to apply them.
5. **Everything shown cites the articles it came from.** A sentence or suggestion the model
   could not tie to one of them is dropped, never shown.

Two other answers are possible, and both are honest:

- *The knowledge base holds nothing about this question*: no stored article shares a word
  with it or its search terms.
- *The knowledge base does not answer this question*: some articles matched, but the model
  found no answer in them. It is not allowed to answer from its own knowledge instead.

**Suggestions are not advice.** They are Daily Scout's inference from the articles it cites,
labelled as such: never legal, medical or veterinary advice, and only as good as the articles
behind them. Read the sources before acting on one.

Planning costs one small call per question, even one the knowledge base cannot answer. Set
`"kb_ask_plan": false` to pick by the question's words alone; then a question that shares no
word with any stored article costs nothing.

### Asking about a stake

Name one of your [stakes](../reference/configuration.md) in a question, as in *"What is new for
the Clinic app?"*, and the search also looks for everything the stake depends on, so it finds
the article about your payment provider that never mentions your app. The stake's description
then goes to the model that plans the search. A question that names no stake sends none.

## What is rising: trends

```bash
dailyscout kb trends --about "pet health" --since 90d
```

```
Rising about pet health: the last 90 days against the 90 days before (64 article(s) counted).

Topics
1. canine obesity — 9 article(s), 2 before (+7)
   - Weight-loss drug trial for dogs — Today's Veterinary Business, delivered 2026-12-14
     https://example.com/dogs
2. pet telehealth — 6 article(s), 1 before (+5)
   ...
```

`kb trends` counts, for each topic and organisation, the articles that named it in the last
window (`--since`, default `90d`) and in the window before, and lists what rose most, with
its latest articles. No model is called, so it costs nothing. `--about TEXT` counts only the
articles those words pick, `--area Europe` only those concerning one area, and `--limit`
caps each list (default 15). An item needs at least two recent articles to be listed.

Trends count names, not meanings: *telemedicine* and *telehealth* are counted apart.

## From another agent or editor: MCP

`dailyscout kb serve` offers the knowledge base to any program that speaks the
[Model Context Protocol](https://modelcontextprotocol.io/), such as a coding assistant or a
chat client. Install the optional extra first:

```bash
pip install "dailyscout[mcp]"     # or: uv sync --extra mcp
```

Then add it to your client. Most clients take a server definition of this shape:

```json
{
  "mcpServers": {
    "dailyscout": {
      "command": "dailyscout",
      "args": ["kb", "serve", "--config", "/path/to/config.json"],
      "env": { "ANTHROPIC_API_KEY": "only needed for the ask tool" }
    }
  }
}
```

In Claude Code, for example: `claude mcp add dailyscout -- dailyscout kb serve --config
/path/to/config.json`.

The client starts the server and talks to it over stdin and stdout; nothing listens on the
network. It offers five tools:

| Tool | What it returns | Model call |
| --- | --- | --- |
| `search` | The articles a query picks, as `kb ask` would pick them without a plan, with what each says about each organisation, topic and place, its areas, its interests and its summary | None |
| `read_page` | A page, exactly as `kb build` writes it; start with `index.md` | None |
| `trends` | What `kb trends` prints, as data | None |
| `impact` | What [`dailyscout impact`](../reference/cli.md#dailyscout-impact) prints, as data: what has affected your stakes, or one of them, and what was checked | None |
| `ask` | The same answer `kb ask` prints, as data: sections, suggestions, figures and sources | A planning call and one answer |

`search`, `read_page`, `trends` and `impact` are free, so an agent can do its own reading and
reasoning with its own model. Of a stake, `impact` returns its name alone, never your
description of it. The server only reads: no tool writes anything, and `read_page` can return only
the pages the build would write, never `notes/` or any other file, whatever path it is
given. It needs a built knowledge base, and reads the latest one on every call, so a
`kb build` while it runs is picked up straight away.

## Your notes, and your files

The build writes only the files it owns, which it records in `.dailyscout-kb.json`:

- **`notes/` is yours.** The build never reads, writes or deletes anything in it.
- **The pages are the build's.** Each page says so in its first line. Edits to a page are
  overwritten by the next build; write in `notes/` and link to the pages from there.
- **A file the build did not write is never overwritten.** If one sits where a page would go,
  the build stops before writing anything, names the file and exits `1`. Move it, and build
  again.
- Pages that are no longer produced, for example after you remove an interest, are deleted.

Delete the whole directory at any time: the next build writes it again from the store,
identically and without calling the model.

## Cost

Each article is sent to the model once, ever. A build costs one scoring-sized call per
`batch_size` new articles, so a daily run delivering 10 articles adds about two calls per
build. Each build logs its calls and tokens, as a run does.

The first build after weeks of history has more to catch up on. At most
`kb_max_articles_per_build` articles (default 300) are sent per build. The rest are logged
and taken by the next build, so 90 days of history is spread over a few builds.

With `kb_scope: "kept"`, each kept article costs one extraction too, about as much as a
delivered one; `collect_max_per_run` bounds how many a run keeps.

A question costs one small planning call (unless `kb_ask_plan` is `false`) and at most one
call to your summarising model, carrying up to `kb_ask_max_articles` articles. Each
`kb ask` logs its usage, as a run does. `kb trends` costs nothing, and over MCP, `search`,
`read_page`, `trends` and `impact` cost nothing.

## What it does not do

- **Its pages are not prose.** A page is a list of one-sentence statements, each from one
  article. Only an answer to a question draws across articles, and every sentence of it
  cites them.
- **It does not merge names.** "Acme" and "Acme Corp" get separate pages, as do
  "telemedicine" and "telehealth".
- **It does not re-read history.** An article is extracted once. Adding an interest later
  does not re-examine articles already extracted, and articles pruned from history before
  their first build are never included.
- **It does not judge.** Which organisations a model names in a summary varies between
  models and runs. Nothing measures how complete or useful the pages are.
- **It does not promise good answers.** Every sentence of an answer cites a stored
  article, but whether the model read those articles well, and whether the right ones were
  picked, nothing measures. Check the sources.
- **It does not hold a conversation.** Each question stands alone.

## Untrusted text

Summaries were written by the model from articles published by others, so the extraction
step treats them as untrusted data, as the digest does. The model's answers are checked:
names and statements have length limits, and themes must be one of your interests. Every
page escapes what it shows, so a hostile title cannot become a link, an image or HTML. Only
`http` and `https` article links are clickable.

Asking treats your question the same way, since over MCP it may come from another program
that has itself read hostile text. An answer can cite only the articles it was given, and
`kb ask` removes control characters from everything it prints, so stored text cannot move
the cursor, recolour or clear your terminal.

What remains: an article can still colour the statement made about it, or the answer that
cites it. Because every statement and every sentence links its source, you can always
check it. An MCP client's own model reads the same third-party text; the tools tell it to
treat that text as data, but what it does with it is up to the client.

## Settings

| Key | Default | |
| --- | --- | --- |
| `kb_path` | `knowledge-base` beside the store | Where the pages are written |
| `kb_min_mentions` | `3` | Articles an organisation needs before it gets a page |
| `kb_max_articles_per_build` | `300` | Most articles sent to the model in one build |
| `kb_scope` | `"delivered"` | `"kept"` to learn from every relevant article a run scored, not only the digest |
| `kb_ask_max_articles` | `30` | Most articles one question sends to the model |
| `kb_ask_plan` | `true` | Whether one small call plans the search before a question is answered |

The knowledge base lives in the article store. Its records are **not** pruned by
`retention_days`, so a page keeps citing an article after the article's own history is
gone. They grow by a few rows per delivered article.

# Knowledge base

After a few weeks of digests, Daily Scout has delivered hundreds of articles. The knowledge
base organises that history into plain Markdown pages that you own: one per organisation that
keeps coming up, one per interest in your profile, and one per month. Every statement on
every page links the article it came from.

You can also [ask it questions](#asking-it-a-question), from the command line or from another
agent or editor over [MCP](#from-another-agent-or-editor-mcp), and get answers that cite the
articles they come from.

It is built from what has already been delivered. It fetches nothing, and it does not
change your digests.

## Building it

```bash
dailyscout kb build
```

Run it after `dailyscout run` has delivered at least once. It takes `--config PATH` and
`--verbose`, like `run`.

A build has two steps:

1. **Extract.** Every delivered article that has not been extracted yet is sent to your
   scoring model (`model_filter`, or `model`), once. From the article's stored title,
   summary and reason for selection, the model names the organisations it concerns, with
   one sentence on what the article says about each, and the profile `interests` it
   matches. The answers are kept in the article store.
2. **Write.** Every page is written from what the store holds. No model is called in this
   step, so it costs nothing, and the same history always produces the same files.

With nothing delivered yet, the build says so and writes nothing.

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
- **The change log** lists, for each build, the pages it created and the pages it added to,
  with the articles responsible.

Any Markdown editor or viewer opens the pages, and a folder of linked Markdown files works
as an Obsidian vault as it is.

## Asking it a question

```bash
dailyscout kb ask "What has Acme done this quarter?"
```

```
Acme raised prices for its business plan. [1]
Acme hired a new chief risk officer. [2]

Sources:
[1] Acme raises prices — Wire, delivered 2026-11-02
    https://example.com/acme
[2] Acme reshuffles — Wire, delivered 2026-10-05
    https://example.com/acme-cro
```

Build the knowledge base first: asking reads what `kb build` has extracted. It takes
`--config PATH` and `--verbose`, like `run`.

1. **Daily Scout picks the articles**, without a model. An organisation the question names
   brings in all its articles; the rest are ranked by the words they share with the question.
   At most `kb_ask_max_articles` (default 20) are picked.
2. **The model answers from those articles alone**, in one call to your summarising model
   (`model_summarize`, or `model`). It is given each article's title, source, what it says
   about each organisation and, while the article's history is kept, its summary and the
   reason it was selected.
3. **Every sentence shown cites the articles it came from.** A sentence the model could not
   tie to one of them is dropped, never shown.

Two other answers are possible, and both are honest:

- *The knowledge base holds nothing about this question*: no stored article shares a word
  with it. No model is called, so this costs nothing.
- *The knowledge base does not answer this question*: some articles matched, but the model
  found no answer in them. It is not allowed to answer from its own knowledge instead.

Ask about what was delivered, in the words articles use. Picking is by words, not meaning:
"pricing changes at Acme" finds every article about Acme, but "price rises" does not find an
article that only says "Acme charges more".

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
network. It offers three tools:

| Tool | What it returns | Model call |
| --- | --- | --- |
| `search` | The articles a query picks, as `kb ask` would pick them, with what each says about each organisation, its interests and its summary | None |
| `read_page` | A page, exactly as `kb build` writes it; start with `index.md` | None |
| `ask` | The same cited answer `kb ask` prints, as data | One |

`search` and `read_page` are free, so an agent can do its own reading and reasoning with its
own model. The server only reads: no tool writes anything, and `read_page` can return only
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

A question costs at most one call to your summarising model, carrying up to
`kb_ask_max_articles` articles, and nothing when no stored article matches it. Each
`kb ask` logs its usage, as a run does. Over MCP, `search` and `read_page` cost nothing.

## What it does not do

- **It does not write prose.** A page is a list of one-sentence statements, each from one
  article. Nothing summarises across articles.
- **It does not merge names.** "Acme" and "Acme Corp" get separate pages.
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
| `kb_ask_max_articles` | `20` | Most articles one question sends to the model |

The knowledge base lives in the article store. Its records are **not** pruned by
`retention_days`, so a page keeps citing an article after the article's own history is
gone. They grow by a few rows per delivered article.

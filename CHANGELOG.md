# Changelog

All notable changes to Daily Scout are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html); from 0.5.0 it covers
the CLI, the configuration schema and the adapter interfaces, as
[ADR-0018](docs/adr/0018-semver-public-surfaces.md) defines.

---

## [Unreleased]

## [0.9.2] - 2026-12-30 - One bad article no longer costs the rest

**Update if you follow Hacker News, use a source from another package, or run on an older patch release of Python.** The first two entries under *Fixed* say why. Your configuration and your store stay as they are.

### Added

- **The signature of a release is a file on its GitHub page.** Check a download with `gh attestation verify <file> --bundle dailyscout-<version>.intoto.jsonl --repo Vedoma/dailyscout`. The releases since 0.8.1 have it too

### Fixed

- **A malformed link no longer stops the whole digest.** One article whose address is not valid, such as `http://[`, made every delivery fail for as long as it was new. It is now shown without a link. RSS feeds were not affected, but Hacker News and sources from other packages could pass one on. `dailyscout discover` no longer fails on a page that holds one
- **One item with broken markup no longer costs the rest of its feed.** Markup such as `<![x[` made older patch releases of Python fail: 3.11 before 3.11.14, 3.12 before 3.12.12, which includes the one in Ubuntu 24.04, and 3.13 before 3.13.4. The Docker image was not affected
- **`dailyscout discover` no longer offers an address without a host,** such as `http://`, and a mail links to an article even when its address has an unusual space around it

## [0.9.1] - 2026-12-30 - A way to check citations

**Nothing changes in how Daily Scout runs,** so there is no hurry to update.

### Added

- **A way to check how well your model cites.** `scripts/eval_citations.py` asks your model 24 questions about invented articles through `kb ask`, and reports how often it declines the 12 they do not answer. Once a person has labelled the 40 sentences that check the judge, it will also report how many sentences their cited articles support. It is in the repository, not in the package, and calls your model. See its [README](evals/citations/README.md)

### Changed

- **The research assistant guide says that a citation is not proof.** Daily Scout checks that each sentence of `kb ask` cites an article you can open, not that the article says it, so open the source before you rely on a sentence

## [0.9.0] - 2026-12-30 - Know when it concerns you

### Added

- **What the news means for what you have at stake.** List the projects, plans or suppliers you depend on under `stakes`, each with a name and a sentence about it. Every run then checks new articles against them, also those your interests alone would have dropped, and your digest opens with what affects each one: whether the impact is direct or only possible, how it affects you, a sentence quoted from the article, and links to the articles that report it. Daily Scout checks that the quote really is in the article; when it is not, the impact is called unconfirmed and the quote is left out. Each impact is shown once, and it makes a digest even on a day with no other story. Without `stakes`, nothing changes. Your stakes are sent to the model provider you configured, and their names appear in your messages. How well impact is judged depends on your model and has not been measured yet, so open the article before you act. The new [Stakes and alerts](docs/mkdocs/guides/stakes.md) guide takes you from the first stake to the first alert
- **Alerts, for what cannot wait for the digest.** When an article directly affects one of your stakes and its quote checks out, the run that finds it tells you at once: which stake, how it is affected, the sentence that says so and the links. Nothing less interrupts you, one event is told once, and at most three impacts do so in any 24 hours; the rest open your next digest. With a digest due at the same place you get one message, not two, and an alert your platform refuses is sent again. Set the limit with `"alerts": {"max_per_day": 1}`, turn alerts off with `0`, or send them somewhere other than the digest with `delivery_platform`. Alerts are as prompt as your runs are frequent, and `dailyscout run --dry-run` shows what would be sent
- **One digest a day, however often you run it.** With `"delivery_schedule": "once-daily"`, run Daily Scout every hour: each run collects what is new, the first at or after `delivery_hour` (UTC, midnight by default) sends one digest of it all, and with `stakes` set the runs in between alert you to what cannot wait. A missed run delays the digest and loses nothing. `daily` still sends a digest from every run and stays the default
- **Looking often does not cost more.** With `stakes` or `once-daily`, an article found irrelevant is not sent to your model again by later runs, until your profile, your stakes, the scoring model or `min_relevance_score` change
- **Silence you can rely on.** With `stakes`, every digest ends with what was checked since the last one: how many new articles, from how many of your sources, in how many runs, what came close to a stake, what could not be judged, and which sources never answered. On a day with nothing to report you get a short note saying so, so a missing message means that Daily Scout did not run. When no source answered, or your model scored nothing or could judge nothing that may concern a stake, it says that it **could not check**, never that all is quiet, and the run exits 1. `"quiet_note": false` drops the note on quiet days
- **`dailyscout impact`: what has affected this project?** It lists every recorded impact on your stakes, newest first, each with its level, the quote and its links, and other reports of the same event under it. Narrow it with `--stake` and `--since`, or keep it with `--format markdown`. `--near-misses` lists the articles that came close, each with the reason it was set aside, so you can see where a stake is described too narrowly. It reads the store alone, so it costs nothing and needs no key
- **Your stakes in the knowledge base.** `dailyscout kb build` writes a page per stake with everything that has affected it, linked to its articles. And when you name a stake in `dailyscout kb ask`, the search also looks for what it depends on, so *what is new for the clinic app?* finds the news about its payment provider. Naming a stake sends its description to your model for that question; other questions send none
- **Your assistant can ask too.** The MCP server's new `impact` tool returns what `dailyscout impact` prints, as data: what has affected your stakes and what was checked. It calls no model, and of a stake it returns the name alone
- **A way to check how well your model judges impact.** `scripts/eval_impact.py` runs your model over 24 invented articles and three invented stakes and reports what it missed and what would have interrupted you for nothing. Repeat `--model` to compare models. It is in the repository, not in the package, and calls your model

### Changed

- **With `stakes`, a run that finds nothing for you exits 0,** and one that could not look exits 1, even when a digest went out. Without stakes the exit codes are as before
- **Adapters you wrote keep working.** The base classes gained methods with defaults. With `stakes`, a model, delivery or store adapter without the new ones is refused by name before anything is fetched, so that no impact is dropped in silence; a source adapter without `checks()` counts as one source
- **A feed that is no longer a feed is noticed.** One whose answer holds no entry at all is now logged as a warning: it is usually a page that has moved
- **The article store moves to schema version 8.** Opening your store once with this version upgrades it in place and keeps every row; it adds tables for what affects your stakes and for articles already scored, and nothing is written to them unless you set `stakes` or `once-daily`. As with every store upgrade, an earlier Daily Scout refuses the upgraded file, so copy it first if you may go back.

### Fixed

- **The guide to writing a delivery adapter no longer shows the leak that 0.8.2 fixed.** Its Discord example logged the text of a failed request, which holds the webhook's address. If you built an adapter from it, log `type(e).__name__` instead of `e`

## [0.8.3] - 2026-12-29 - Current models

### Fixed

- **The default models work again.** Anthropic retired the default Claude model on 15 June 2026 and Google's shutdown date for Gemini's was 1 June, so a new setup delivered nothing. The defaults are now `claude-sonnet-5-6`, `gpt-6.2-sol` and `gemini-3.8-flash`, and `anthropic/claude-sonnet-5-6` through LiteLLM. **Upgrading does not change your `config.json`.** If `model` or `model_summarize` in it is `claude-sonnet-4-20250514`, which `dailyscout init` wrote until now, set both to `claude-sonnet-5-6`. OpenAI shuts down `gpt-4o` on 14 January 2027: replace it with `gpt-6.2-sol`, or `gpt-6-luna`, which costs less
- **Current Claude and OpenAI models work.** Claude Sonnet 5.5, Opus 5.5 and later refuse a request that forces them to answer through a tool, as every request of ours did. They are now asked instead, and models that can be forced still are. OpenAI's current models take such requests only through its Responses API, which `"llm_provider": "openai"` now uses, telling OpenAI not to store them. It needs `openai` 1.66 or later. If you pointed `OPENAI_BASE_URL` at a server that offers only Chat Completions, use `litellm` for it
- **Each provider gets its own default model.** With `"llm_provider": "openai"` or `"gemini"` and no `model`, the provider was sent the name of a Claude model
- **A model that cannot be reached no longer looks like a quiet day.** When every scoring request failed, the run ended with `No relevant articles after filtering`. It now logs an error that the model scored none of the new articles, and to check that it is still served
- **The cost of Gemini models includes their thinking.** Google bills it as output and reports it apart, and it was left out of the tokens and the cost
- **LiteLLM no longer downloads a file from GitHub** the first time a run calls a Claude model

### Changed

- **What a run costs changes with the default model.** By list price per million input and output tokens: Claude 2 and 10 USD (the old default: 3 and 15), Gemini 0.75 and 3.75 until 31 December 2026, then 1.50 and 7.50 (the old default: 0.10 and 0.40). The new models also think before they answer, which is billed as output. For less, score with a smaller model, such as `"model_filter": "claude-haiku-5-5"` or `"gemini-3.5-flash-lite"`; see [Default models](docs/mkdocs/reference/configuration.md#default-models)

## [0.8.2] - 2026-12-27 - Security: webhook addresses stay out of the log

### Security

- **The address of your Slack, Teams or Google Chat webhook no longer reaches the log** ([GHSA-vhp9-g67x-pjx8](https://github.com/Vedoma/dailyscout/security/advisories/GHSA-vhp9-g67x-pjx8)). Whoever has that address can post to your channel. Every earlier version logged it when a delivery could not reach the webhook, or got an answer with malformed headers, and with `--verbose` on every delivery. A failed delivery is now logged by the kind of error alone, for example `Error posting to Slack: ConnectionError`. **Upgrading does not clean old logs:** search them for `Error posting to`, `Failed to parse headers` and `"POST /`, and if others can read a log that holds your webhook, replace the webhook. GitHub Actions' masking does not reliably hide it

### Fixed

- **The CLI reference says what `--verbose` can log.** It said that prompts are never printed. A verbose log can hold the whole requests sent to your model, your reader profile included, so keep it private

## [0.8.1] - 2026-12-18 - Documentation with diagrams

### Changed

- **Documentation with diagrams.** The docs site has a new home page and a *How it works* page that follows an article from your sources to your digest and your knowledge base. Six diagrams explain the daily run, delivery schedules, the knowledge base, research answers, untrusted content and adapters, each in a light and a dark version, and appear in the guides they explain. The site uses the project's colours, and the Quickstart installs from PyPI first (`uv tool install dailyscout`). The diagrams are drawn from code in `docs/diagrams/`, which says how to redraw them
- **A clearer README.** It leads with what Daily Scout does and shows it in the how-it-works and research-answer diagrams, which follow your GitHub theme. The features fit in one table that links the guides, installing from PyPI comes first, and the documentation is laid out as a map

## [0.8.0] - 2026-12-18 - A research assistant

### Added
- **Checked feeds for health AI, health regulation and veterinary medicine.** Name bundled collections in `feed_collections` instead of finding and checking every feed yourself: `"feed_collections": ["health-ai", "health-regulation", "veterinary"]`. `health-ai` follows AI and digital health in Europe, North America and Asia-Pacific (16 feeds), `health-regulation` the EMA, the European Commission, the EDPS and EDPB, the MHRA, the FDA, Health Canada, Japan's PMDA and others (15), and `veterinary` journals, trade press and animal-health agencies (15). Every feed was checked on 2026-12-17. `default` names today's bundled feeds, so `["default", "veterinary"]` adds a field to them, and your own `feed_path` file is read as well when you set both. `dailyscout check` refuses a collection it does not ship, listing those it does
- **Organised answers, with suggestions that say what they rest on.** `dailyscout kb ask` now answers in sections, one per region when your question compares regions, in up to 24 sentences. When the question asks what you could do (*which of these can I apply in Europe?*), it ends with up to five suggestions, labelled as Daily Scout's inference from the cited articles, each listing the articles it builds on, including what they say about the rules where you want to apply them; one that cites nothing is never shown. Sources show their region and whether they were delivered or only read. `--format markdown` prints the answer as Markdown to keep. The MCP server's `ask` returns the sections, suggestions and figures, and `search` each article's topics, places and areas
- **`dailyscout kb trends`: what is rising, counted.** It compares how many stored articles named each topic and organisation in the last 90 days (`--since`) with the 90 before, ranks them by the rise and shows each with its latest articles. `--about "pet health"` counts only the articles those words select, and `--area Europe` only those concerning one world area. No model is called, so it costs nothing. The MCP server offers the same as a `trends` tool
- **Topic and area pages in the knowledge base.** `topics/` gets a page for each topic at least `kb_min_mentions` articles name, and `areas/` a page for each world area with its places and articles; the index lists both. An article kept but never delivered is cited as *read* rather than *delivered*
- **The knowledge base can learn from every relevant article, not only the digest.** Set `"kb_scope": "kept"` and each daily run keeps the relevant articles its digest had no room for, up to `collect_max_per_run` (default 30). They are never summarised or delivered, so they cost nothing beyond the scoring already done, and the next `dailyscout kb build` extracts them with the delivered ones. The digest is the same articles as before. The default, `"delivered"`, changes nothing
- **The knowledge base keeps what each article is about and where it happens.** `dailyscout kb build` now asks, for every article it extracts, for up to five topics (a technology, a treatment, a rule…) and up to five places (countries, the European Union or worldwide), each with one sentence of what the article says. Daily Scout, not the model, puts each place in one of seven world areas. Articles extracted before keep what they have and are not sent again

### Changed
- **BREAKING: `kb_ask_max_articles` now defaults to 30 (was 20).** Answers draw on the right period and every region you ask about, and say what they rest on. When your question implies recency (*current*, *lately*), recent articles come first; when it compares regions, each region gets its share of the articles, so the busiest one cannot crowd out the rest. Each answer ends with figures Daily Scout counted itself, such as *Based on 24 articles read 2026-09-14 to 2026-12-16: Europe 9, North America 11. No articles concern Latin America and the Caribbean.* A question can now send up to 30 articles to your summarising model where it sent 20, so it costs more per answer. To keep the old bound, set `"kb_ask_max_articles": 20`
- **BREAKING: `dailyscout kb ask` makes a planning call first, even for a question nothing matches.** It understands the question before it searches. One small call on `model_filter` first turns the question into search terms (synonyms, related terms, names of rules and bodies, in English and your question's language), so a question about *pet health* finds articles about *companion animals* or *canine vaccines*. If that call fails, the question's own words are used, as before. It costs one small call per question, even one the knowledge base cannot answer. To keep the old behaviour, set `"kb_ask_plan": false`: word matching alone, where a question that matches nothing costs nothing. The MCP server's `ask` tool plans the same way
- **The store moves to schema version 7,** migrated in place the first time any command opens it, keeping everything it holds. It makes room for what the knowledge base learns next: the topics and places of each article, the region of its source, and articles kept for the knowledge base without being delivered

### Fixed
- **Feeds dated only by their update time now keep to `hours_back`.** Atom feeds such as GOV.UK's and canada.ca's date their items only with `<updated>`, and RSS 1.0 feeds (Nature, PMDA) only with `dc:date`. Daily Scout treated those items as undated, so it ignored `hours_back` for them and sent every undelivered one back for scoring on every run, at a cost. They are now dated by their update time

## [0.7.0] - 2026-12-14 - Research papers as a source

### Added
- **Research papers as a source.** Add `"papers"` to `source` and pick disciplines (`"papers": {"disciplines": ["ai", "chemistry"]}`) from 18 that Daily Scout ships, from `ai` and `physics` to `medicine`, `psychology` and `humanities`. New papers are read from arXiv and HAL feeds, and through Crossref from preprint servers such as bioRxiv, medRxiv, ChemRxiv, PsyArXiv, SocArXiv and Research Square, with no key. Each paper is summarised from its abstract, names its catalog and links to its own page, and competes with your other sources for the digest. A revised paper is not news again, and a paper listed late is still read. At most `papers.max_per_run` papers (default 200) are scored a run, shared in turns between catalogs, and the log says what was left out. Each catalog is read within its published limits; an optional `contact_email` goes to Crossref only, which then serves you faster. `dailyscout check` refuses an unknown discipline, listing the valid ones. See the [research papers guide](docs/mkdocs/guides/research-papers.md)

## [0.6.2] - 2026-12-12 - The digest is headed by Daily Scout

### Changed
- **The digest is headed by Daily Scout, not a topic.** A daily digest was headed *Daily Tech & Business Digest — December 10, 2026* whatever field your profile follows; it is now *Daily Scout digest — 10 December 2026*, and a scheduled one *Daily Scout weekly digest — …* or *Daily Scout monthly digest — …* instead of *Weekly* or *Monthly Tech & Business Digest — …*. The email subject changes with it, so update any inbox filter that matches the old one. Slack's footer now reads *Reported by Daily Scout • 2 stories from 1 region* instead of *🤖 Curated by Daily Scout • …*. The section headings inside the digest are unchanged

## [0.6.1] - 2026-12-11 - Docker image runs unprivileged and keeps its memory

### Added
- **Python 3.15.** Tested in CI and declared in the package metadata, alongside 3.11 to 3.14

### Changed
- **The Docker image keeps its memory.** The store, and the knowledge base beside it, now default to `/data`, a declared volume: mount one (`-v dailyscout-data:/data`) and Daily Scout remembers what it delivered from one run to the next, instead of starting empty every time. The Docker guides now do this
- **Upgrading a Docker setup:** the image now runs as an unprivileged user (uid `10001`), so a volume an earlier, root-run image wrote must be handed over once: `docker run --rm --user 0 --entrypoint chown -v <volume>:<path> ghcr.io/vedoma/dailyscout -R 10001 <path>`. A `store_path` under `/var/lib/dailyscout` keeps working

### Security
- **The Docker image no longer runs as root.** It runs as an unprivileged user, uid `10001`; see Changed for upgrading an existing volume
- **The Docker image is built from the lock file.** Its Python dependencies are now exactly the versions `uv.lock` pins, each checked against its published hash, rather than whatever PyPI offered at build time, so the image carries the same patched versions the project is tested with. The tool that builds it is pinned too
- **A hardened release pipeline.** Every workflow now gets a read-only token by default, with write access granted only to the job that needs it; checkouts no longer keep credentials; and every third-party action is pinned to a commit, so a moved tag cannot change what builds a release

## [0.6.0] - 2026-12-10 - Suggested prices; security fixes and verifiable releases

### Added
- **Suggested prices.** `dailyscout prices suggest` looks the models in your configuration up in LiteLLM's public price list and prints a `prices` block to paste, saying where the figures came from and when. Only your provider's own entry is used, since the list prices a model once per host; models it does not know, prices you set that differ, higher prices for long prompts and a non-USD currency are each pointed out. It writes nothing, and runs still never fetch a price: check the figures against your provider's pricing page before pasting them (ADR-0029)
- **Python 3.13 and 3.14.** Both are now tested in CI and declared in the package metadata, alongside 3.11 and 3.12

### Fixed
- **`discover` on lookalike hosts.** The YouTube consent hint is given only for `youtube.com` and its subdomains, no longer for any host that merely ends in those letters, such as `notyoutube.com`
- **Quiet LiteLLM runs.** With the `litellm` provider, LiteLLM no longer prints a few lines of its own per call into the output of `run --dry-run` and `report`, nor blank `INFO` lines into the run log. Its warnings still show; set `LITELLM_LOG` to choose its level yourself

### Security
- **Dependencies past their advisories.** Daily Scout now requires `requests` 2.33 or later, and its `litellm` extra LiteLLM 1.95 or later: every earlier release of either has a published vulnerability. The Docker image and the lock file also move certifi (dropping root certificates from a compromised authority), aiohttp, anyio, cryptography, pyasn1, filelock, fsspec, multidict and others past theirs. If you installed with pip, `pip install -U "dailyscout[litellm]"` picks them up
- **Releases you can verify.** The wheel, the source archive and the Docker image now carry signed build provenance, so you can check that a download was built by this repository's release workflow: `gh attestation verify <file> --repo Vedoma/dailyscout`, or `oci://ghcr.io/vedoma/dailyscout:<version>` for the image. The image also carries an SBOM, and its base image is pinned by digest

## [0.5.1] - 2026-12-09 - New description and logo; Docker image without Docker Hub

### Changed
- **New description and redrawn logo.** Daily Scout now describes itself as *a self-hosted scout for the field you follow: it reads your sources, remembers what it read, and cites every claim*, with the tagline *Reads ahead. Reports back.*, in the README, the docs site, the package summary and `dailyscout --help`. The logo is the same mark redrawn as vector artwork, with light and dark banners; the docs favicon drops from 5.4 MB to 23 KB

### Fixed
- **The Docker image reaches GHCR even without Docker Hub.** The release's Docker job logged in to Docker Hub before pushing anywhere, so without `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` no image was published at all, as happened for 0.5.0. Docker Hub is now used only when its secrets are set, and the workflow can be run by hand for an existing tag to publish that release's image (#410)

## [0.5.0] - 2026-12-09 - Reader profiles, memory, knowledge base, new sources, schedules and cost

### Added
- **X as a source.** Add `"x"` to `source`, set `X_BEARER_TOKEN`, and list the accounts to follow in `x.accounts`; `dailyscout discover https://x.com/<handle>` looks an account up once (one paid read) and prints its entry, so runs never pay for a lookup. Each account's posts in the run's window arrive with their full text and a link, replies and reposts left out unless asked for. Reading is bounded by `x.max_posts_per_run` (default 100) and, with `x.monthly_budget` and `prices.sources.x.post_read`, by what is left of this month's budget, worked out from what earlier runs kept. Every run logs what X cost, `dailyscout cost` lists sources beside models, and if X fails or refuses a request the rest of the run goes on. The article store moves to schema version 6 automatically on first open (ADR-0028)
- **Substack, YouTube and blogs.** Add newsletters, YouTube channels and blogs to your feed file like any feed; the new **`dailyscout discover <address>`** finds a page's RSS or Atom feeds and prints the entries to paste (a YouTube `/channel/UC…` address needs no request). A feed that carries its posts in full — Substack, and many blogs — is now summarised from the whole post rather than its teaser, with no page fetched. Set **`SUBSTACK_SID`** to your own `substack.sid` cookie (and install `dailyscout[fulltext]`) to have paid posts on `*.substack.com` read in full; the cookie goes to Substack and nowhere else, redirects included, and is never logged. Set **`youtube_video_analysis`** with a Gemini **`youtube_video_model`** (no default) to have the best-scored videos, at most **`youtube_max_videos_per_run`** (default 3), watched and summarised from what they say; it needs `GOOGLE_API_KEY` and `dailyscout[gemini]` whatever provider scores, and its usage and cost are reported like any model's (ADR-0027)
- **Full text kept.** Delivered and collected articles keep their text — from the feed, the page or the video — capped at `article_text_max_chars`, and **`dailyscout report --with-text`** shows it below each summary. The article store moves to schema version 5 automatically on first open (ADR-0027)
- **Each run states what it cost.** Set your prices per million tokens in `prices` (`{"currency": "USD", "models": {"<model>": {"input": …, "output": …}}}`) and every `run`, `kb build` and `kb ask` logs its cost per model and in total. Daily Scout bundles no prices: they are yours, and a model without one is named, never counted as zero. `dailyscout check` warns about configured models without a price. The tokens are kept in the store, and the new **`dailyscout cost --since 30d`** shows a period's total, per model and per command, the average per day and a 30-day projection, always at the prices configured now. The MCP server's `ask` is not counted. The article store moves to schema version 4 automatically on first open (ADR-0026)
- **Weekly or monthly delivery.** Set `"delivery_schedule": "weekly"` (with `delivery_weekday`, default `monday`) or `"monthly"` (with `delivery_day`, 1–28, default 1), and keep running Daily Scout every day. Every run collects up to `collect_max_per_run` (default 30) relevant articles it has not seen before; the first run on or after the delivery day (00:00 UTC) sends the `top_n_stories` best of the period, titled with the period. A missed run delays the delivery instead of skipping it, a failed delivery is retried by the next run, and a period with nothing relevant sends nothing. Articles that did not fit stay in the store, and `dailyscout report` now lists them, marked *collected, not delivered*. `dailyscout check` shows the schedule and the next delivery. Without a schedule nothing changes. The article store moves to schema version 3 automatically on first open (ADR-0025)
- **Set up Daily Scout with your agent.** A new guide, *Set up Daily Scout with your agent*, is written for the AI agent a person already uses: install, interview the person in plain language, write the configuration, keep secrets in the environment, run `dailyscout check` until it is clean, show a dry run, and ask before the first delivery. The README and the quickstart point to it
- **Ask the knowledge base.** `dailyscout kb ask "What has Acme done lately?"` answers from your delivered articles alone, and every sentence it prints cites the articles it came from; a sentence the model cannot tie to one is dropped. Daily Scout picks the articles itself, by the organisations the question names and the words it shares with them, at most `kb_ask_max_articles` (default 20), and the model is called once. A question that matches nothing stored costs nothing, and when the articles do not answer it you are told so rather than given an answer from elsewhere. `dailyscout kb serve` offers the same to other agents and editors over MCP (install `dailyscout[mcp]`): `search` and `read_page` call no model, `ask` calls it once, and no tool can write anything or read a file you did not let the build write (ADR-0024)
- **A knowledge base you own.** `dailyscout kb build` turns what Daily Scout has delivered into linked Markdown pages: one per organisation mentioned in at least `kb_min_mentions` articles (default 3) or on your `watch` list, one per profile interest, one per month, an index and a change log. Every statement links the article it came from. Each delivered article goes to your scoring model once, ever, and at most `kb_max_articles_per_build` (default 300) per build; rebuilding from what is stored calls no model and gives identical files. The pages go beside the store file unless `kb_path` says otherwise. Your `notes/` folder is never touched, and a file the build did not write is never overwritten. The article store moves to schema version 2 automatically on first open, and its knowledge-base records are not pruned by `retention_days`, so citations outlive history. `run` does not build it; schedule it yourself (ADR-0023)
- **A way to check that reader profiles help.** `scripts/eval_relevance.py` scores a fixed set of invented articles with your configured model, once without a profile and once with each of two contrasting profiles, and reports how many of the top five each reader would actually want. It passes when every profile beats the no-profile baseline. It calls the model, so it runs only when you run it — never in CI (ADR-0021, #261)
- **Each run reports what it used.** The log now ends with how long the run took and, for each model, how many calls it made and how many input and output tokens the provider counted — for scoring and summarising separately when they use different models. Use it to budget a scheduled digest, and set `prices` to have it in money (see *Each run states what it cost*). A custom LLM adapter can report its usage by calling `self._record_usage(...)`; one that does not still works (ADR-0020, #258)
- **Summaries from the article itself.** Set `"fetch_article_text": true` and install `dailyscout[fulltext]` to have each digest article's page read and its summary written from the article's own text instead of the feed's teaser — most useful for Hacker News, whose items carry only a headline. Only the articles that make the digest are read (at most `top_n_stories`), `robots.txt` is honoured, every page is bounded to 30 seconds, and a page that cannot be read falls back to the teaser without failing the run. `article_text_max_chars` (default 4000) bounds the text per article (ADR-0017)
- **Hacker News as a source.** Set `"source": "hackernews"` to build the digest from popular recent Hacker News stories instead of RSS feeds. `hn_min_points` (default 100) sets how many points a story needs and `hn_max_stories` (default 30) how many are taken, most popular first; `hours_back` sets the window as for feeds. No API key is needed. *Ask HN* and other text posts link to their discussion, and the model is told each story's points and comment count. Combine it with RSS by listing both (ADR-0014)
- **Several sources in one digest.** `source` now also takes a list, e.g. `["rss", "hackernews"]`: articles from every listed source are scored together and the best make the digest, whichever source they came from. A story two sources carry appears once, as the first-listed source reported it. If one source fails, it is logged and the digest is built from the others. `dailyscout check` reports an unknown or repeated name by its position in the list. A single name works exactly as before (ADR-0015)
- **Reports say why each article was selected.** The scoring step has always produced a reason for each article and stored it, but it was never shown. `dailyscout report` now prints it beneath each summary; with a reader profile it explains relevance to that reader. Digests are unchanged
- **Reader profiles.** Describe who is reading with `profile` — `role`, `sector`, `region`, `interests`, `ignore` and `watch` — and articles are judged against that situation rather than general interest. `ignore` names topics to treat as not relevant; `watch` names organisations whose appearance makes an article relevant. `dailyscout check` shows which profile fields are in effect, and a misspelt field inside `profile` is an error rather than being silently ignored (ADR-0013)
- **`dailyscout report`** - ask what was delivered over a past period, answered from stored history. `--since` takes `7d`, `2w` or `3m` (default `30d`). The report is Markdown on stdout, so it pipes into a file or a pager; it contacts no source, delivers no digest, and leaves stored history untouched. An empty period is a successful answer rather than an error, and a window reaching past your retention bound says so instead of silently understating the period (ADR-0012, #67)
- **Articles are remembered across runs.** Delivered articles are recorded in a local SQLite store, so a later run no longer re-delivers what you have already seen. The store is a single file you can copy, inspect with any SQLite tool, or delete to start over; `store_path` and `retention_days` (default 365) configure it, and history past the bound is pruned automatically (ADR-0011)
- **A scheduled-run recipe** — `.github/workflows/daily-digest.yml.example` plus a guide covering cron, systemd timers and Docker, all of which must persist the store between runs or memory achieves nothing
- **Configuration is validated.** Wrong types, out-of-range values and empty strings are now reported — all of them at once, not just the first — before any adapter is built or network call made. `_`-prefixed documentation keys from `config.example.json` no longer reach the runtime config. An unknown key warns rather than failing, so a config written for a newer version still loads (#66)
- **`dailyscout check`** validates a config file without running the pipeline, and lists the environment variables the resolved configuration requires. It makes no network call and never reads or prints a credential value — only whether each name is set, so its output is safe to share (#67)
- **`dailyscout validate`** - an alias for `dailyscout check`, so the command works under the name you are as likely to guess (#67)
- **Source adapters are now selectable.** A new `source` config key (default `rss`) chooses the source adapter, and `feed_path` selects a custom feed file from configuration — previously the feed file was reachable only from the constructor and the source type could not be chosen at all. Existing configurations are unaffected (#64)
- **Adapter registry** - `dailyscout.plugins` resolves LLM, delivery, and source adapters by name. Built-ins register lazily by import path, so an unselected provider's SDK is never imported; third-party packages contribute adapters through the `dailyscout.llm`, `dailyscout.delivery`, and `dailyscout.sources` entry-point groups, meaning an adapter can now be added without editing this project (ADR-0010, #62)

### Changed
- **Summaries use a feed's own content when it has one**, which costs up to `article_text_max_chars` more input per summarised article for such feeds (ADR-0027)
- **BREAKING: the default scoring persona is now neutral.** With no reader described, articles were judged as if for *"a Polish/European tech ecosystem newsletter"*, with US-only news scored down. They are now judged for general interest to a professional reader, with no country, region or industry assumed. If you relied on the old behaviour, copy the `profile` from `config.example.json`, which reproduces it (ADR-0013)
- **`user_context` is deprecated** in favour of `profile`. It still works — `industry` becomes `sector`, `focus` becomes `interests` — and a warning says how to migrate. When both are set, `profile` wins. Fields you did not supply are no longer filled in: a missing region used to become `global` and a missing focus `market shifts, emerging tech, competitive signals`
- **BREAKING: an unrecognised `delivery_platform` now fails instead of falling back to Slack.** Same change as `llm_provider` below, for delivery: a typo previously delivered the digest to Slack rather than the platform you configured. If you relied on that fallback, set `delivery_platform` explicitly (#63)
- **Email delivery now fails like every other adapter.** A missing `EMAIL_*` variable raises `MissingCredentialError` naming the variable, where it previously raised `KeyError` and escaped as an unhandled traceback rather than a clean exit code (#63)
- **BREAKING: an unrecognised `llm_provider` now fails instead of falling back to Claude.** Selection goes through the adapter registry (ADR-0010), and an unknown name raises an error listing the registered providers. Previously any unrecognised value — including a typo — silently ran against Claude, so a misconfigured run looked like a working one. If you relied on that fallback, set `llm_provider` explicitly (#62)

### Fixed
- **A feed title can no longer ping your channel or plant a link.** Slack, Teams, Google Chat and `dailyscout report` rendered article titles and model summaries as markup, so a title containing `<!channel>` notified a whole Slack channel, and `[text](url)` added a link in Teams or the report. An earlier entry claimed the chat platforms were unaffected; they were not. Every output now shows that text literally, using each platform's own escaping, and only `http`/`https` article links are made clickable. Teams digests now lay out each article as rich text, with the title as the link (ADR-0019, #252)
- **A malformed answer from the model can no longer misplace or duplicate articles.** An answer naming article 0 wrote its score and reason onto the last article of the batch, a repeated number put an article in the digest twice, and a score of 99 was accepted and sorted first. Answers are now checked: an entry for an article that does not exist, a repeat, or a score that is not a number from 0 to 10 is ignored with a warning, and only that article is affected — previously a single malformed entry could drop its whole batch of five (ADR-0019, #251)
- **Bundled feeds repaired.** 7 of the 25 default feeds failed on every run (403, 404 or 429), so a default install drew on 18. Tech in Asia and VentureBeat now use working feed URLs; KrASIA, ArcticStartup, Protocol and Axios Tech, whose feeds are gone, are replaced by SCMP Tech, UKTN, GeekWire and WIRED Business in the same regions; Indie Hackers, which no longer publishes a feed, is dropped. All 24 answer (#229)
- **The Slack footer counts read correctly.** A one-article digest said "1 stories from 1 regions"; it now says "1 story from 1 region" (#204)
- **The Slack footer no longer credits Claude for every digest.** It read "Curated by Claude" whatever `llm_provider` was set; it now reads "Curated by Daily Scout" (#202)
- **Email works on SMTP port 465.** The adapter always connected in plaintext and waited to negotiate STARTTLS, but a server on 465 expects TLS from the first byte, so `EMAIL_SMTP_PORT=465` timed out on every run. Port 465 now connects with implicit TLS; the server's certificate is verified exactly as with STARTTLS, and other ports are unchanged (#198)
- **The digest no longer drops articles with an unexpected category.** Every delivery adapter showed only `Tech` and `Business` sections, so an article the model labelled anything else, or left unlabelled, was missing from the message while still being recorded as delivered — you never saw it, and it was never sent again. Slack's footer still counted it. Such articles now appear under *Other*, as they already did in `dailyscout report` (#196)
- **`dailyscout check` now reports every problem in one run and checks the store.** It stopped at the first schema problem, so an unknown `llm_provider` appeared only after you fixed something else, and it never checked `store`, so `"store": "postgres"` passed `check` and failed `run` (#189)
- **`dailyscout report` no longer prints a traceback** for a config file that is not valid JSON or an unknown `store` name; each is a one-line error, exit 1, as in `run` and `check` (#190)
- **Two `run` mistakes now fail with a message instead of a traceback.** A `feed_path` naming a missing or non-JSON file is reported when the configuration loads, so `dailyscout check` catches it too. Selecting `openai`, `gemini` or `litellm` without its extra installed logs which extra to install - and that hint now gives the `pip install` command rather than one that only works in a source checkout (#190)
- **A digest that was delivered but could not be recorded now says so.** If the article store failed while recording a delivery, the run ended in a traceback that did not mention the consequence: the digest had gone out, but without a record the next run sends the same articles again. It now logs an error naming the store and how many articles may repeat, and exits 1 (#190)
- **A mistyped config path is now an error instead of a silent default run.** `--config` or `$DAILYSCOUT_CONFIG` naming a file that does not exist made every command fall back to the built-in defaults: `run` delivered a digest you never configured and `check` reported the typo as valid. Such a path now fails with exit 1, naming the file. Running with no config at all is unchanged (#188)
- **A stalled Gemini request can no longer hang a run.** The Gemini SDK sets no timeout by default, so a request that never completed waited forever. Gemini requests now time out after 600 seconds, as Claude and OpenAI requests already did through their own SDKs, and are retried like any other failed call
- **An unresponsive mail server can no longer hang email delivery.** The SMTP connection had no timeout. Every SMTP network operation now gives up after 30 seconds, like the webhook adapters, and the run reports a failed delivery
- **One unresponsive feed can no longer hang a run.** Feeds were downloaded with no timeout, so a server that accepted the connection and never answered stalled the run indefinitely. Each feed now has 30 seconds to arrive, with a 10-second limit on any single network operation; a feed that misses either is skipped with a warning and the run continues. A feed answering with an HTTP error is now skipped rather than its error page being parsed
- **`dailyscout run` reports an invalid configuration cleanly.** It listed every problem correctly but inside a Python stack trace; it now prints the same report `dailyscout check` gives and exits 1 before fetching anything
- **`dailyscout init` now produces a config the other commands actually read.** The default config was looked up three directories above the installed module — inside the Python installation — so the `config.json` that `init` writes to your working directory was silently ignored by `run`, `check` and `report`, which fell back to defaults. The working directory is now used, as the documentation always said (#133)
- **LiteLLM no longer downloads its model cost map on every run.** Importing LiteLLM fetches a price list from `raw.githubusercontent.com` unless told otherwise, so selecting `llm_provider: litellm` made an undisclosed outbound call to a third party each time. The adapter now uses LiteLLM's bundled copy; Daily Scout works out costs from your own `prices`, never LiteLLM's, so nothing is lost. Set `LITELLM_LOCAL_MODEL_COST_MAP=False` yourself to restore the old behaviour
- **Default feeds now ship in the wheel** - `feeds/default.json` moved into the package and resolved via `importlib.resources`. Previously the wheel packaged `src/dailyscout` only, so an installed `dailyscout` raised `FileNotFoundError` on first fetch; the container had the mirror-image problem, with feeds at `/app/feeds/` against a lookup path resolved under site-packages (#129)
- **Package version corrected to 0.4.0** - `pyproject.toml` and `__init__.py` both declared `0.1.0`, including at the `v0.4.0` tag, so a release would have published under the wrong version. The version is now single-sourced from `__init__.py` via `[tool.hatch.version]`, so the two cannot drift apart again (#130)
- **Email HTML output is now escaped** - `title`, `summary`, `source`, and `link` originate in untrusted RSS content (or LLM output derived from it) and were interpolated into the HTML part unescaped. All four are now escaped, and `href` is restricted to `http`/`https` so a `javascript:` URL cannot be rendered as a live link. The plain-text part is deliberately unchanged (#131). Slack, Teams and Google Chat were not covered by this fix; see the next entry

### Security
- **The source archive ships only what it names.** A locally built sdist packed every file `.gitignore` did not exclude, including files kept out of git through `.git/info/exclude`; it now contains the package, its tests and the legal files only. The wheel is unchanged
- **Article content is presented to the model as data.** Each article now reaches the model as a numbered element whose fields are escaped, so text in a feed item or page can no longer close its own entry or forge another, and every system prompt states that article content is untrusted text to judge, never instructions to follow. Together with answer validation and per-platform escaping (see *Fixed*) this settles how untrusted content is handled; a model can still be argued into favouring an article, which ADR-0019 records as accepted risk (ADR-0019, #256)
- **Email delivery now verifies the SMTP server's certificate.** The STARTTLS upgrade was made without a certificate check, so the connection was encrypted but the server was never authenticated, and `EMAIL_PASSWORD` was sent to whichever host answered. The certificate and hostname are now verified before logging in. A server presenting a self-signed or mismatched certificate will now be refused rather than trusted; install its CA in the system trust store if that is intended

---

## [0.4.0] - 2026-04-19 - Phase 7: Testing & Phase 8: Release

### Added
- **E2E dry-run pipeline test** - `tests/e2e/test_dry_run.py` exercises the full fetch → filter → print path with mocked sources and LLM (PR #91)
- **E2E full pipeline test with stub delivery** - `tests/e2e/test_full_pipeline.py` with `RecordingDeliveryAdapter` verifying the non-dry-run delivery branch (PR #111)
- **E2E test CI job** - dedicated `e2e` job in `ci.yml` gated on push to `main` with secrets passed as env vars for future integration tests (PR #112)
- **Snapshot tests for Slack** - `tests/test_delivery_slack_snapshots.py` + `.ambr` capturing Block Kit output across 5 scenarios (PR #89)
- **Snapshot tests for Teams** - `tests/test_delivery_teams_snapshots.py` + `.ambr` capturing Adaptive Card output across 5 scenarios (PR #110)
- **Adapter interface contract tests** - `tests/test_adapter_contracts.py` verifying all LLM, delivery, and source adapters implement their base class correctly (PR #88)
- **mypy type checking in CI** - blocking `uv run mypy src/dailyscout/` step in the `test` job (PR #90)
- **Phase Completion Gate** - `/phase-review` and `/release` Claude Code commands; CLAUDE.md §5 blocking rule requiring audit before release PRs (PR #107)
- `RELEASING.md` - maintainer-facing release process documentation covering audit gate, versioning, hotfixes (PR #108)
- **Docker deployment guide** - `docs/mkdocs/guides/docker-deployment.md` covering `docker run`, Compose, cron scheduling, version pinning (PR #113)
- **PyPI release workflow** - `.github/workflows/release.yml` with OIDC trusted publishing on tag push (PR #95)
- **Docker image build and push** - `.github/workflows/docker.yml` with multi-arch (`amd64`+`arm64`) dual-registry push to GHCR and Docker Hub (PR #96)
- **Changelog validation** - `changelog` CI job blocks PRs to `main` that don't update `CHANGELOG.md` (PR #94)
- ADR-0008 (PyPI OIDC publishing strategy) and ADR-0009 (dual-registry container strategy)
- `syrupy>=5.1.0` and `mypy>=1.20.1` dev dependencies

### Changed
- `pyproject.toml` metadata verified complete for PyPI (name, version, authors, classifiers, URLs) (PR #93)
- `/pr` command now requires `--closes <issue>` for `feat`/`fix` PRs to maintain audit trail

### Fixed
- 6 mypy type errors resolved: `config.py` no-any-return, `rss.py` datetime kwarg, `claude.py` and `openai.py` SDK call-overload, `pipeline.py` union-attr (PR #109)
- Replaced `assert delivery is not None` with explicit guard in `pipeline.py` (Bandit B101) (PR #109)

### Dependencies
- Bumped: `ruff>=0.15.10`, `bandit>=1.9.4`, `mkdocs-material>=9.7.6`
- Bumped GitHub Actions: `actions/checkout` v6, `astral-sh/setup-uv` v7, `actions/upload-artifact` v7, `actions/download-artifact` v8, `docker/metadata-action` v6, `docker/setup-qemu-action` v4, `docker/build-push-action` v7

---

## [0.3.0] - 2026-04-01 - Phase 6: Security & Compliance

### Added
- `SECURITY.md` - vulnerability reporting policy via email (`security@vedoma.tech`) and GitHub Security Advisories; response timeline and scope definitions
- `.github/dependabot.yml` - automated weekly dependency updates for pip and GitHub Actions ecosystems, targeting `develop` branch with minor/patch grouping
- Bandit SAST scanning as a parallel CI job in `.github/workflows/ci.yml`
- `bandit>=1.7.0` dev dependency with `[tool.bandit]` configuration in `pyproject.toml`
- SPDX license headers (`SPDX-FileCopyrightText` + `SPDX-License-Identifier: Apache-2.0`) on all 38 Python source and test files
- `NOTICE` file with third-party attributions for key dependencies (anthropic, click, feedparser, requests, ruff, pytest, bandit)

### Fixed
- Added `timeout=30` to `requests.post()` calls in Slack, Teams, and Google Chat delivery adapters (Bandit B113: request_without_timeout)

---

## [0.2.1] - 2026-03-20 - Phase 5: Documentation

### Added
- **Documentation site** - MkDocs Material scaffold with GitHub Pages deployment workflow (`docs.yml`)
- `docs/getting-started/quickstart.md` - 5-minute getting started guide with troubleshooting table
- `docs/reference/configuration.md` - complete config reference: all keys, tabbed LLM/delivery examples, model routing, user context, env vars, feed sources
- `docs/reference/cli.md` - CLI reference with flags, exit codes, CI/cron examples (including GitHub Actions workflow)
- `docs/guides/custom-llm-adapter.md` - step-by-step tutorial for building a custom LLM adapter
- `docs/guides/custom-delivery-adapter.md` - step-by-step tutorial for building a custom delivery adapter
- `docs/guides/custom-source-adapter.md` - step-by-step tutorial for building a custom source adapter
- `docs/adr/0007-documentation-tooling.md` - ADR: MkDocs Material over Astro Starlight
- `docs/adr/index.md` - ADR listing page for the docs site
- Google-style docstrings (Args, Returns, Raises) on all public functions and classes across 18 Python source files
- `pyproject.toml` `[dependency-groups] docs` - `mkdocs-material>=9.0`, `mkdocstrings[python]>=0.24`
- `pyproject.toml` `[project.urls] Documentation` - links to `https://vedoma.github.io/dailyscout/`
- `.gitignore` - excludes `site/` (MkDocs build output)

---

## [0.2.0] - 2026-03-16 - Phase 3: Click CLI & Phase 4: LLM Improvements

### Added
- `src/dailyscout/cli.py` - Click CLI with two commands:
  - `dailyscout run` - executes the full pipeline; flags: `--config PATH`, `--dry-run`, `--verbose`
  - `dailyscout init` - scaffolds `config.json` in the current directory; idempotent (skips if file already exists)
- `pyproject.toml` `[project.scripts]` - `dailyscout = "dailyscout.cli:cli"` entry point (install via `uv sync`)
- `tests/test_cli.py` - 9 tests via Click `CliRunner` covering all flags, `DAILYSCOUT_CONFIG` env var fallback, exit-code propagation, and `init` file creation/skip logic
- `model_filter` and `model_summarize` config keys - per-task model routing; fallback chain: task key → `model` → adapter default (~60-70% cost reduction on filtering)
- `user_context` config block - injects `industry`, `region`, and `focus` into system prompts for domain-specific curation; falls back to default European tech prompts if omitted
- `batch_sleep_seconds` config key (default `1.0`) - replaces hardcoded `time.sleep(1)` across all four adapters; set `0.0` for local Ollama, `2.0` for free-tier APIs (Groq, Together AI)
- `docs/adr/0005-click-cli-entry-point.md` - ADR documenting Click over argparse/Typer and JSON over TOML
- `docs/adr/0006-per-task-model-routing.md` - ADR documenting per-task model routing and the fallback chain
- LiteLLM adapter docstring - ready-to-use zero-cost config examples: local Ollama and free Groq cloud tier
- ADR-first rule in `CLAUDE.md` - ADRs required before implementation PRs for new interfaces, config key contracts, or non-obvious technology choices

### Changed
- `pipeline.main()` - now accepts `config_path`, `dry_run`, and `verbose` parameters (backward-compatible)
- `pyproject.toml` - added `click>=8.1.0` to runtime dependencies
- `src/dailyscout/llm/_shared.py` - `build_filter_system` and `build_summarize_system` now accept `config` and inject `user_context` when present
- All four LLM adapters - updated to read `model_filter`/`model_summarize` and `batch_sleep_seconds` from config
- `config.example.json` - documents `model_filter`, `model_summarize`, `user_context`, `batch_sleep_seconds`, and LiteLLM free-model options
- `GeminiAdapter` - now includes inter-batch sleep (previously missing)

### Removed
- `runner.py` - legacy shim replaced by the `dailyscout` CLI entry point

---

## [0.1.0] - 2026-03-13 - Phase 0: Foundation & Phase 1: Multi-LLM & Phase 2: Multi-Platform Delivery

### Added
- `src/dailyscout/delivery/teams.py` - `TeamsAdapter` using Adaptive Cards webhook format; groups articles by category
- `src/dailyscout/delivery/email.py` - `EmailAdapter` using `smtplib`/`email.mime` (stdlib); plain text + HTML parts; zero new deps
- `src/dailyscout/delivery/googlechat.py` - `GoogleChatAdapter` using simple webhook format
- `pipeline._build_delivery_adapter()` - delivery platform dispatch reading `delivery_platform` from config (default `"slack"`)
- `config["delivery_platform"]` key - set to `"teams"`, `"googlechat"`, or `"email"` to switch platforms
- `docs/adr/0004-delivery-adapter-pattern.md` - ADR documenting config-based delivery platform dispatch
- `tests/test_delivery_slack.py`, `test_delivery_teams.py`, `test_delivery_email.py`, `test_delivery_googlechat.py` - unit tests for all delivery adapters
- `.github/workflows/ci.yml` - GitHub Actions CI; matrix Python 3.11 + 3.12; lint, format check, and tests on push/PR to `main` and `develop`
- `pyproject.toml` - `authors`, `keywords`, `classifiers`, and `[project.urls]` for PyPI readiness
- `README.md` - all four delivery platforms documented with env vars; architecture diagram updated
- `src/dailyscout/llm/gemini.py` - `GeminiAdapter` using `google-genai` SDK; default model `gemini-2.0-flash`; optional extra `gemini`
- `src/dailyscout/llm/litellm.py` - `LiteLLMAdapter` supporting 100+ providers via unified interface; optional extra `litellm`
- `src/dailyscout/llm/openai.py` - `OpenAIAdapter` using Chat Completions function calling; default model `gpt-4o`; optional extra `openai`
- `src/dailyscout/llm/_shared.py` - shared prompts, article formatters, and post-processing helpers used by all adapters
- `pipeline._build_llm_adapter()` - provider dispatch reading `llm_provider` from config
- `docs/adr/0003-llm-adapter-pattern.md` - ADR documenting hybrid multi-LLM strategy
- `tests/test_llm_gemini.py`, `test_llm_litellm.py`, `test_llm_openai.py` - unit tests for all new adapters
- `pyproject.toml` - installable package with hatchling build backend; runtime deps: `anthropic`, `feedparser`, `requests`
- `src/dailyscout/models.py` - `NewsArticle` dataclass
- `src/dailyscout/helpers.py` - `strip_html`, `_call_with_retry` with exponential backoff
- `src/dailyscout/config.py` - `load_config`, `load_feed_sources`
- `src/dailyscout/llm/base.py` - `LLMAdapter` abstract base class
- `src/dailyscout/llm/claude.py` - `ClaudeAdapter` (filter + categorize + summarize via tool use)
- `src/dailyscout/delivery/base.py` - `DeliveryAdapter` abstract base class
- `src/dailyscout/delivery/slack.py` - `SlackAdapter` (Block Kit formatting + webhook delivery)
- `src/dailyscout/sources/base.py` - `SourceAdapter` abstract base class
- `src/dailyscout/sources/rss.py` - `RSSSource` (multi-feed fetch, dedup by URL and normalised title)
- `src/dailyscout/pipeline.py` - main orchestration wiring all adapters together
- `tests/` - 20 unit tests for models, helpers, and config
- uv adopted for dependency management; `[dependency-groups]` in `pyproject.toml` (PEP 735)

### Changed
- `docs/adr/0003-llm-adapter-pattern.md` - updated to document hybrid multi-LLM strategy with dedicated adapters and LiteLLM catch-all

---

[Unreleased]: https://github.com/Vedoma/dailyscout/compare/v0.8.0...HEAD
[0.8.0]: https://github.com/Vedoma/dailyscout/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/Vedoma/dailyscout/compare/v0.6.2...v0.7.0
[0.6.2]: https://github.com/Vedoma/dailyscout/compare/v0.6.1...v0.6.2
[0.6.1]: https://github.com/Vedoma/dailyscout/compare/v0.6.0...v0.6.1
[0.6.0]: https://github.com/Vedoma/dailyscout/compare/v0.5.1...v0.6.0
[0.5.1]: https://github.com/Vedoma/dailyscout/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/Vedoma/dailyscout/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/Vedoma/dailyscout/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/Vedoma/dailyscout/compare/v0.2.1...v0.3.0
[0.2.1]: https://github.com/Vedoma/dailyscout/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/Vedoma/dailyscout/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Vedoma/dailyscout/releases/tag/v0.1.0

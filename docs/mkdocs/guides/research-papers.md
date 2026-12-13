# Research papers

Daily Scout can read the new papers of the fields you follow, from open catalogs that need
no key: arXiv and HAL through their feeds, and preprint servers such as bioRxiv, medRxiv,
ChemRxiv and PsyArXiv through Crossref (ADR-0030). You pick disciplines; Daily Scout knows
which catalogs serve each. Papers are scored against your profile with everything else
you read, and the relevant ones arrive in your usual digest, each summarised from its
abstract and linked to its own page.

## Turn it on

Add `"papers"` to `source` and name your disciplines:

```json
{
  "source": ["rss", "papers"],
  "papers": {
    "disciplines": ["ai", "chemistry"],
    "max_per_run": 200,
    "contact_email": "you@example.org"
  }
}
```

| Key | What it does | Default |
| --- | --- | --- |
| `disciplines` | The disciplines to read, from the table below. At least one. | required |
| `max_per_run` | The most papers one run passes on to be scored, across all catalogs. At least 1. | `200` |
| `contact_email` | Your address, sent to Crossref only, which then serves you faster. | none |

`dailyscout check` refuses an empty list, and names a discipline it does not know with
the ones it does. No environment variable is needed.

## Disciplines

| Id | Discipline | Read from |
| --- | --- | --- |
| `ai` | AI and machine learning | arXiv `cs.AI`, `cs.CL`, `cs.CV`, `cs.LG`, `stat.ML` |
| `computer-science` | Computer science | arXiv `cs` |
| `mathematics` | Mathematics | arXiv `math` |
| `statistics` | Statistics | arXiv `stat` |
| `physics` | Physics | arXiv's physics archives, astrophysics excepted |
| `astronomy` | Astronomy and astrophysics | arXiv `astro-ph` |
| `materials` | Materials science | arXiv `cond-mat.mtrl-sci` |
| `engineering` | Engineering | arXiv `eess`; engrXiv |
| `economics` | Economics and finance | arXiv `econ`, `q-fin` |
| `biology` | Biology | bioRxiv; arXiv `q-bio` |
| `medicine` | Medicine | medRxiv |
| `chemistry` | Chemistry | ChemRxiv; arXiv `physics.chem-ph` |
| `earth-sciences` | Earth and environmental sciences | EGUsphere; ESS Open Archive; EarthArXiv |
| `agriculture` | Agriculture | agriRxiv |
| `psychology` | Psychology | PsyArXiv |
| `social-sciences` | Social sciences and education | SocArXiv; EdArXiv |
| `humanities` | Humanities and social sciences | HAL |
| `multidisciplinary` | Multidisciplinary | Research Square; Preprints.org |

The ids are stable: one is never removed or renamed in a minor or patch release. **The
catalogs behind an id are not.** Servers move, and a release may add, move or drop one;
the CHANGELOG says so when it does.

## What a run does

- **It reads the papers each catalog listed in the run's window** (`hours_back`). The
  window is measured from when the catalog listed the paper, not the date the paper
  carries, so a paper that reached a server a few days late is still read.
- **A revised paper is not news.** arXiv's replacements and every later version of a
  preprint are skipped.
- **Each paper arrives with its abstract.** Its summary is written from the abstract, and
  its page is not fetched, even with `fetch_article_text` on. The item names the catalog
  and links to the paper's page, where its abstract and full text are.
- **Some papers have no abstract,** about half of HAL's among them. Such a paper is judged
  and summarised from its title; with `fetch_article_text` on, its page is read like any
  article's.
- **Papers compete with your other sources** for `top_n_stories`, judged against the same
  profile. There is no separate papers section.
- **A catalog that fails is named in the log** (`Papers: ChemRxiv failed (…)`), and the rest
  of the run goes on.
- **Catalogs are read within their published limits,** below. A catalog that answers
  *too many requests* (HTTP 429) contributes nothing that run, and Daily Scout waits as
  long as it asks, up to a minute, before asking that host again.

| Catalog | Limit | Key | Checked |
| --- | --- | --- | --- |
| Crossref | The rate its replies state: one request a second, one at a time, today; three a second with `contact_email`, its *polite pool*, since 2026-07-21 | None | 2026-12-13 |
| arXiv | One request every three seconds, by its terms | None | 2026-12-12 |
| HAL | None stated; Daily Scout reads one feed a run | None | 2026-12-12 |

Daily Scout follows the rate Crossref states in each reply, so a change on Crossref's side
needs no new release.

## What it costs

Every paper passed on is scored by your model, and busy disciplines list hundreds of
papers a day: arXiv's AI categories alone announce several hundred on a weekday. So a run
passes on at most `max_per_run` papers. Each catalog gives its newest paper in turn until
the bound is met, so one busy catalog cannot crowd out the others. The log says what was
left out:

```text
Papers: arXiv — 412 read, 67 kept, 345 left out
Papers: ChemRxiv — 121 read, 67 kept, 54 left out
Papers: 200 kept of 1,050 read; 850 left out by papers.max_per_run (200).
```

If too much is left out, pick fewer disciplines, or raise the bound and pay for the
scoring. With [prices](../reference/configuration.md#cost) set, each run's log states
what it cost.

!!! tip "Run it on the days catalogs announce"
    arXiv announces new papers on weekdays only, and its feed keeps no history: a day
    without a run misses that day's announcement. Crossref and HAL catch up when the window
    covers the gap. A daily run with `hours_back` at 24 reads each paper once.

## Catalogs you add yourself

Anything that publishes a feed can go in your [feed file](sources.md#add-a-source), read by
the `rss` source. That source reads the first `entries_per_feed` items of a feed (20
unless you raise it), skips those dated before the run's window and keeps those it cannot
date. It passes on the item's description, cut to 500 characters, and does not skip
revised papers as the papers source does.

These feeds were checked on 2026-12-13:

| Catalog | Feed | An item carries | Mind |
| --- | --- | --- | --- |
| **arXiv**, any categories | `https://rss.arxiv.org/rss/cs.RO+eess.SY`, categories joined with `+` | The abstract | Replacements come through as new papers. A busy category lists more than 20 papers a day, so raise `entries_per_feed` |
| **ACL Anthology** | `https://aclanthology.org/papers/index.xml` | Its authors and venue, not the abstract | About 1,000 recent additions, each dated by its proceedings, often weeks before it was added: a daily window rarely holds any |
| **PubMed** | Run a narrow search (a MeSH term, a journal list), choose *Create RSS* under the search box, and copy the feed's address | The abstract's first 500 characters; the full abstract is in a field the `rss` source does not read | PubMed adds about 5,000 records a day, so keep the search narrow. The feed lists the search's newest results, 15 unless you choose up to 100 |
| **bioRxiv, medRxiv** by subject | `https://connect.biorxiv.org/biorxiv_xml.php?subject=neuroscience`, `https://connect.medrxiv.org/medrxiv_xml.php?subject=Epidemiology` | The abstract | The 30 newest papers of one subject. Items carry a day but no time, which the `rss` source does not read, so every item is read on every run until it leaves the feed |
| **Research Square** | `https://www.researchsquare.com/rss.xml` | The abstract | Its 1,000 newest preprints, every subject mixed. Times carry no zone and are read as UTC. The `multidisciplinary` discipline reads it already |
| **Copernicus journals** | `https://acp.copernicus.org/xml/rss2_0.xml`, one per journal | The title, authors and citation, then a short plain-language summary, not the abstract; the 500-character cut leaves part of it | The 20 newest papers |
| **EGUsphere** | `https://egusphere.copernicus.org/xml/rss2_0.xml` | As the Copernicus journals | 20 preprints, not in date order, each dated by its first posting, often months before: few fall in a daily window. The `earth-sciences` discipline reads EGUsphere's new preprints with their abstracts |
| **HAL**, any domain | `https://api.archives-ouvertes.fr/search/?q=*:*&fq=level0_domain_s:info&sort=submittedDate_tdate%20desc&rows=100&wt=rss`, with the domain's code (`info`, `sdv`, `phys`…) after `level0_domain_s:` | The abstract, when the deposit has one; titles start with the deposit's id, such as `[hal-05907208]` | `rows` sets how many of the newest deposits it lists; computer science alone takes about 100 in two days. The `humanities` discipline reads the `shs` domain and skips revised versions, which this feed does not |
| **RePEc NEP** | `https://nep.repec.org/rss/nep-mac.rss.xml`, one per report, about 105 of them listed at `nep.repec.org` | The abstract | A report's latest issue, about 15 papers. Papers are dated by year or month, which the `rss` source does not read, so each is read on every run until the next issue. RePEc excludes commercial use |

Some catalogs' feeds are no use to the `rss` source, and the papers source reads them
through Crossref instead:

- **engrXiv:** its feed is gone (HTTP 404). Read it with the `engineering` discipline.
- **Preprints.org:** its feed refuses the `rss` source (HTTP 403). Read it with the
  `multidisciplinary` discipline.
- **agriRxiv:** its feed carries no abstract, only the volume and month. Read it with the
  `agriculture` discipline, whose Crossref records carry the abstract.
- **ChemRxiv** and **ESS Open Archive:** they offer no working feed, and their sites sit
  behind a bot wall since moving platform in 2026. Read them with the `chemistry` and
  `earth-sciences` disciplines.
- **NBER:** its feeds' host (`back.nber.org`) did not answer on 2026-12-12 or 2026-12-13,
  so none is listed here.
- **Materials science** has no open server of its own; the `materials` discipline reads
  arXiv's `cond-mat.mtrl-sci`, its main open stream.

## Why Crossref, and not one aggregator for everything

An aggregator covers every discipline at once, so ADR-0030 weighed them first. Crossref is
the one Daily Scout reads: it is free, needs no key, and finds the preprints registered
since a given time, with their abstracts, the day they are posted. Its records carry no
discipline, so the shipped catalog names the servers whose preprints make up each
discipline. The others, as checked on 2026-12-12:

| Aggregator | Why not |
| --- | --- |
| **OpenAlex** | Its "created since" filters need a paid plan since 2026; free use gets publication dates, which OpenAlex itself calls unreliable for new records. It serves abstracts only as an inverted index, and covers ChemRxiv and agriRxiv poorly. 10 requests a second without a key, 30 with a free one, since 2026-06-27 |
| **Semantic Scholar** | Its API licence is non-commercial, and asks for its name, logo and a link back. One request a second with a free key |
| **DOAJ** | Its feed lists journals newly added to the directory, not articles. Its API allows two requests a second, no key |
| **CORE** | One batch or five single requests per ten seconds without paying; faster use is mostly paid |
| **OpenAIRE Graph** | 60 requests an hour without a token, 7,200 with one |
| **Zenodo** | A general repository rather than a paper catalog. 30 requests a minute since late 2025 |
| **SciELO** | Regional (Latin America), and only through OAI-PMH; no limit found |
| **BASE**, **J-STAGE**, **Google Scholar** | See [what is not covered](#what-is-not-covered) |

## Catalogs Daily Scout does not read yet

Each catalog below would need a reader of its own. ADR-0030 deferred these: they would
make the papers source more precise, not cover more disciplines. Their limits and keys
are as checked on 2026-12-12.

| Catalog | It would add | Not yet, because |
| --- | --- | --- |
| **arXiv's query API** | Catching up after a missed run, which arXiv's feed cannot do | A reader per catalog is deferred. One request every three seconds, no key |
| **INSPIRE-HEP** | High-energy physics records beyond arXiv | Most of its new papers come from arXiv's `hep` archives, which the `physics` discipline reads. 15 requests per five seconds, no key |
| **NASA ADS** | Astronomy and physics beyond arXiv | It needs a personal token. 5,000 requests a day |
| **Hugging Face Daily Papers** | A curated subset of the day's AI papers | Its endpoint is not documented, only seen in others' code |
| **OpenReview** | Machine learning conference submissions | Its limits are not documented, and submissions arrive in bursts around deadlines, not daily |
| **PubMed E-utilities** | All of PubMed by the day each record was added, about 5,000 a day | A reader per catalog is deferred, and so much needs a search of its own. Three requests a second, ten with your own free NCBI key |
| **Europe PMC** | PubMed and the preprint servers in one search | A reader per catalog is deferred. About ten requests a second, unconfirmed, and it answered HTTP 503 at times |
| **bioRxiv's and medRxiv's API** | Each paper's licence | Crossref already reads both servers, with the abstract. No stated limit, no key |
| **EarthArXiv's API** | Each paper's licence | Crossref already reads EarthArXiv, with the abstract. No documented limit, no key. Its `/feed/` is all of eScholarship, not EarthArXiv |
| **Copernicus's OAI-PMH** | The journals' full abstracts, which their feeds lack | A reader per catalog is deferred; Crossref reads EGUsphere. No documented limit, no key |
| **OSF's API** | PsyArXiv, SocArXiv and EdArXiv with each paper's licence, and Law Archive and MetaArXiv, which Crossref does not reach | A reader per catalog is deferred; Crossref reads the first three. About 100 requests an hour without a token, as others report |
| **KC Works** (Humanities Commons) | Humanities deposits, about 1,700 a month | Its newest deposits look barely moderated, some possibly machine-written. 200 requests in a window it does not document |

## What is not covered

- **Catalogs whose terms reserve automated or AI use,** left out of the shipped catalog:
    - **SSRN** has no public API and feeds only per author or ranking; Elsevier reserves
      text and data mining and AI use, and its `robots.txt` blocks AI crawlers.
    - **PhilPapers and PhilArchive** offer feeds only by arrangement, and their
      `robots.txt` excludes AI-written summaries (`ai-train=no, use=reference`).
- **Catalogs that refuse automated reading:** DBLP's website (a bot challenge; only its
  XML dump is sanctioned, and it is no daily feed) and TechRxiv (its `robots.txt`
  disallows the feed, and requests get HTTP 403).
- **Catalogs that need a key, scraping or a paid plan:** Semantic Scholar, J-STAGE, BASE,
  Google Scholar, OpenAlex's date filters, and RePEc's IDEAS API (granted on application,
  for non-commercial use; NEP's feeds are the open route).
- **Searching within a discipline.** Your [profile](../reference/configuration.md#reader-profile) does the
  fine filtering.
- **Full text.** Papers are summarised from their abstracts.
- **PubMed Central** as a daily source: it serves an article's full text, not a feed of new
  ones.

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
- **Catalogs are read within their published limits:** Crossref at the rate it states
  (one request a second today, three with `contact_email`), arXiv three seconds apart.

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
the `rss` source:

- **PubMed:** run a narrow search (a MeSH term, a journal list) on PubMed, choose *Create
  RSS* under the search box, and paste the feed's address into your feed file. PubMed adds
  about 5,000 records a day, so keep the search narrow.
- **Copernicus journals** publish feeds such as `https://acp.copernicus.org/xml/rss2_0.xml`.
- **NBER working papers** and **RePEc's NEP reports** publish feeds on their own sites;
  `dailyscout discover <page>` finds a page's feed.

These items come with whatever the feed carries, which is not always the abstract.

## What is not covered

- **Catalogs whose terms reserve automated or AI use:** SSRN, PhilPapers.
- **Catalogs that need a key, scraping or a paid plan:** Semantic Scholar, J-STAGE, BASE,
  Google Scholar and OpenAlex's date filters.
- **Searching within a discipline.** Your [profile](../reference/configuration.md#reader-profile) does the
  fine filtering.
- **Full text.** Papers are summarised from their abstracts.

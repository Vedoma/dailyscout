---
status: 'accepted'
date: 2026-12-12
decision-makers: [akei9]
---

# ADR-0030: Research Papers — Disciplines From a Shipped Catalog, Read From arXiv, HAL and Crossref

## Status history

- 2026-12-12 - proposed by @akei9 (#502)
- 2026-12-12 - accepted by @akei9 (#503)

## Context

The owner wants Daily Scout to read research papers. A survey of open catalogs by
discipline (issues #497–#501, 2026-12-12) found that most fields have a large open
catalog, and that the friction is in reading them, not in finding them. The owner's
answers of 2026-12-12 set the frame:

1. **Scope:** catalogs that publish feeds, plus **Crossref**, the only free route found
   to ChemRxiv and ESS Open Archive since both moved behind a bot wall in 2026.
2. **Selection:** the reader picks **disciplines** from a list Daily Scout ships; scoring
   against their profile does the fine filtering.
3. **Delivery:** papers are **mixed into the normal digest**.

The scenarios in `docs/spec/behavior/research-papers.feature` (`@AC-paper-1` …
`@AC-paper-11`) were written first.

What the survey and a check on 2026-12-12 established:

- **Crossref carries most preprint servers,** as `posted-content` records under each
  server's DOI prefix. On that day every sampled record had a creation time, and most had
  an abstract and a licence. The records also name the server (`institution`) and, for
  some, the subject (`group-title`):

  | Server | Prefix | Created 8–11 Dec 2026 | Tells servers apart by |
  | --- | --- | --- | --- |
  | bioRxiv, medRxiv (openRxiv) | `10.64898` | 1,300 | `institution` |
  | Research Square | `10.21203` | 2,064 | — |
  | Preprints.org | `10.20944` | 704 | — |
  | PsyArXiv | `10.31234` | 438 | — |
  | ChemRxiv | `10.26434` | 290 | — |
  | SocArXiv | `10.31235` | 260 | — |
  | EGUsphere (Copernicus) | `10.5194` | 158 | `institution` |
  | ESS Open Archive (Authorea) | `10.22541` | 135 | DOI stem `essoar` |
  | EarthArXiv | `10.31223` | 37 | — |
  | engrXiv | `10.31224` | 29 | — |
  | EdArXiv | `10.35542` | 2 | — |

  New bioRxiv and medRxiv DOIs have used `10.64898` since 2025-12-01; `10.1101` had no new
  records. agriRxiv (`10.31220`) has about 16 a month, with abstracts.
- **arXiv is not in Crossref.** Its DOIs are registered with DataCite. Its RSS feeds
  (`https://rss.arxiv.org/rss/<cat>+<cat>`) carry the abstract, mark each item
  `new`, `cross`, `replace` or `replace-cross`, are empty on days without an announcement,
  and keep no history. Its metadata, abstracts included, is CC0, and arXiv explicitly
  allows notification tools that link to its abstract pages.
- **HAL** outputs RSS from its search API; its humanities and social-sciences domain
  (`level0_domain_s:shs`) adds about 450 records a day.
- **Volume.** arXiv's AI categories alone announce hundreds of papers on a weekday.
  Everything a source returns is scored by the model, so reading must be bounded.
- **Licences.** Crossref treats metadata as facts but says abstracts belong to their
  publishers or authors; bioRxiv, medRxiv and ChemRxiv authors may choose non-commercial
  or no-reuse terms. Daily Scout's digest already carries its own summary and a link,
  as it does for news.
- **Crossref limits** changed twice in 2025–2026. Since 2026-07-21, list queries are
  limited to 1 request a second in the public pool and 3 in the "polite" pool, which a
  `mailto` contact address in the request selects.

## Decision Drivers

- **Only open interfaces:** feeds and documented APIs, within their published limits. No
  scraping, no key, no paid tier.
- **Bounded cost:** the number of papers scored per run is capped, and the cap is shared
  fairly between catalogs.
- **No new dependency:** `requests` and `feedparser` are already used.
- **The configuration stays small:** the reader names disciplines, not catalogs or DOI
  prefixes. Which catalogs serve a discipline is Daily Scout's to maintain.
- **Sources stay stateless,** and the pipeline free of adapter names (ADR-0010). Whether a
  paper was delivered is the store's to decide, as for every source.

## Considered Options

- **Papers as feeds in the reader's own feed file.** Rejected by the owner's answer 2:
  every reader would have to find and maintain the URLs, and Crossref has no feed.
- **A search query per catalog.** Rejected by the owner's answer 2: a query to maintain
  for each catalog, where the profile already judges relevance.
- **OpenAlex as one adapter for every discipline.** Rejected: since 2026 its "created
  since" filters need a paid plan, it serves abstracts only as an inverted index, and it
  covers ChemRxiv and agriRxiv poorly.
- **An adapter per catalog** (arXiv API, PubMed E-utilities, Europe PMC, OSF, INSPIRE, NASA
  ADS). Deferred: it would add precision, not reach, and #497–#501 stay open for it.
- **One `papers` source over a shipped catalog of feeds and Crossref queries** (chosen).

## Decision

### Configuration

```json
"source": ["rss", "papers"],
"papers": {
  "disciplines": ["ai", "chemistry"],
  "max_per_run": 200,
  "contact_email": "reader@example.org"
}
```

| Key | Values | Default |
| --- | --- | --- |
| `disciplines` | a non-empty list of discipline ids from the table below | required |
| `max_per_run` | integer ≥ 1: papers kept per run, across all catalogs | `200` |
| `contact_email` | an address sent to Crossref, selecting its polite pool | none |

`dailyscout check` refuses a `papers` source without disciplines (`@AC-paper-3`) and an
unknown discipline, listing the valid ids (`@AC-paper-2`). Unknown keys inside `papers`
are refused, as inside `x`. Nothing in `papers` is a secret, and no environment variable
is needed.

The discipline ids are part of the configuration's public surface (ADR-0018): an id is
never removed or renamed in a minor or patch release. **Which catalogs serve an id is
not:** a catalog may be added, moved or dropped in any release, with a CHANGELOG entry.

### The shipped catalog

A file in the package, `src/dailyscout/feeds/papers.json`, maps each discipline id to
its name and its catalogs. A catalog is either an RSS feed or a Crossref query:

```json
"chemistry": {
  "name": "Chemistry",
  "catalogs": [
    {"name": "ChemRxiv", "crossref": {"prefix": "10.26434"}},
    {"name": "arXiv", "feed": "https://rss.arxiv.org/rss/physics.chem-ph"}
  ]
}
```

A Crossref query is a `prefix`, optionally narrowed by `institution` (the record's server)
or `doi_stem` (the start of the DOI's suffix). The file's format is internal: readers do
not write it. The first release ships:

| Id | Name | Catalogs |
| --- | --- | --- |
| `ai` | AI and machine learning | arXiv `cs.AI+cs.CL+cs.CV+cs.LG+stat.ML` |
| `computer-science` | Computer science | arXiv `cs` |
| `mathematics` | Mathematics | arXiv `math` |
| `statistics` | Statistics | arXiv `stat` |
| `physics` | Physics | arXiv's physics archives, astrophysics excepted |
| `astronomy` | Astronomy and astrophysics | arXiv `astro-ph` |
| `materials` | Materials science | arXiv `cond-mat.mtrl-sci` |
| `engineering` | Engineering | arXiv `eess`; engrXiv |
| `economics` | Economics and finance | arXiv `econ+q-fin` |
| `biology` | Biology | bioRxiv; arXiv `q-bio` |
| `medicine` | Medicine | medRxiv |
| `chemistry` | Chemistry | ChemRxiv; arXiv `physics.chem-ph` |
| `earth-sciences` | Earth and environmental sciences | EGUsphere; ESS Open Archive; EarthArXiv |
| `agriculture` | Agriculture | agriRxiv |
| `psychology` | Psychology | PsyArXiv |
| `social-sciences` | Social sciences and education | SocArXiv; EdArXiv |
| `humanities` | Humanities and social sciences | HAL, domain `shs` |
| `multidisciplinary` | Multidisciplinary | Research Square; Preprints.org |

Every feed URL and Crossref query is checked against the live catalog in the
implementation; a catalog that fails that check is left out and named in the PR.

### Reading

The `papers` source is a registered source (ADR-0010), combined with others as any source
is (ADR-0015). For each picked discipline, in configuration order, it reads each catalog
once; a catalog serving two picked disciplines is read once.

- **RSS:** the feed is parsed as the RSS source parses feeds. arXiv items announced as
  `replace` or `replace-cross` are skipped (`@AC-paper-6`), and the `arXiv:… Announce
  Type: … Abstract:` preamble is removed from the abstract.
- **Crossref:** `GET https://api.crossref.org/works` with
  `filter=prefix:<p>,type:posted-content,from-created-date:<date>`, sorted by `created`,
  newest first, paged with Crossref's cursor. `institution` and `doi_stem` are applied to
  each record. A record whose DOI ends in a version above 1 (`/v2`, `_v2`, `.v2`) is
  skipped, and records that share a DOI once the version is removed are one paper
  (`@AC-paper-6`).
- **The window** is the run's `hours_back`, measured from when the catalog listed the
  paper: arXiv's announcement, HAL's submission, Crossref's `created` time. A paper
  listed late is therefore read when it is listed (`@AC-paper-7`).

Each paper becomes an article (`@AC-paper-1`):

| Field | Value |
| --- | --- |
| `title` | the paper's title |
| `link` | arXiv's or HAL's abstract page; `https://doi.org/<DOI>` for Crossref |
| `description` | the abstract as plain text, first 500 characters |
| `text` | the abstract as plain text, capped at `article_text_max_chars` |
| `source` | the catalog's name, e.g. `arXiv`, `bioRxiv`, `ChemRxiv` |
| `region` | the discipline's name |
| `published` | the listing time above |

Because `text` is set, the summary is written from the abstract and
`fetch_article_text` never fetches a paper's page (ADR-0017, `@AC-paper-5`). The abstract
is untrusted source content like any feed text (ADR-0019).

### The bound

Papers are kept newest first, by turns: each catalog contributes one paper per round
until `max_per_run` papers are kept or every catalog is exhausted (`@AC-paper-8`). The log
says, per catalog, how many papers were read and how many were left out. A catalog stops
being read once it can no longer contribute.

### Limits and failures

- **Rate:** requests to one host are made one at a time. Crossref's are spaced to stay
  within the limit its response headers state, and otherwise one a second, or three a
  second with `contact_email`. arXiv's are at least three seconds apart, as its terms ask
  (`@AC-paper-10`).
- **Contact address:** `contact_email` is sent as `mailto` in the `User-Agent` of requests
  to `api.crossref.org`, and to no other host (`@AC-paper-10`).
- **Failure:** a catalog that times out, refuses or returns an error is logged by name and
  contributes nothing; the other catalogs and sources still run (`@AC-paper-9`). An HTTP
  429 stops that catalog for the run.

### Delivery

Nothing changes in delivery (owner's answer 3). Papers are scored with every other article
against the reader's profile and compete for `top_n_stories` (`@AC-paper-4`). A paper's
item shows its summary and its catalog's name, and links to the paper's page, where its
abstract and full text are (`@AC-paper-11`).

### What stays out

- **Catalogs whose terms reserve automated or AI use:** SSRN, PhilPapers.
- **Catalogs without a key-free, scrape-free route:** Semantic Scholar (non-commercial
  licence), J-STAGE (forbids storing data for 24 hours), BASE (IP whitelisting), Google
  Scholar (no API), and ChemRxiv's and ESS Open Archive's own sites (bot wall; Crossref
  reaches both).
- **Catalogs a reader adds as feeds themselves:** a PubMed saved search, NBER, RePEc NEP
  reports, Copernicus journals. The RSS source reads them today, and the guide says how.

## Consequences

### Positive

- Eighteen disciplines from two kinds of catalog, with no key, no new dependency and no
  change to delivery.
- One Crossref reader covers thirteen servers, and later servers are a line in the catalog
  file.
- Summaries come from the abstract, so no paper's page is fetched.

### Negative

- **The bound cuts arbitrarily within a catalog.** Past `max_per_run`, the oldest papers
  of the run's window are not scored at all. A reader with a busy discipline narrows the
  list or raises the bound, and pays for the scoring.
- **A missed run loses arXiv's announcement,** because its feed has no history. Crossref
  catalogs recover when the window covers the gap.
- **Crossref's abstracts belong to their authors or publishers.** Daily Scout summarises
  them and links to the paper, as it does with news, but it does not check each record's
  licence.
- **The catalog's contents need upkeep.** Servers change prefixes and platforms, as
  bioRxiv and ChemRxiv did in 2025–2026.

### Neutral

- A paper that makes no digest is scored again if a later run's window still includes it,
  as for any source.
- `region` holds a discipline's name for papers, as it holds `X` for posts.

## Compliance

- [ ] api-contracts:
  - §2: `papers`, its keys and the discipline ids;
  - §3.4: the `papers` source.
- [ ] technical-spec: the source section gains papers; §5 lists abstracts as untrusted.
- [ ] Enforcement mechanism:
  - a test for each `@AC-paper-` scenario, offline, against recorded feed and Crossref
    responses;
  - a test that the bound is never exceeded and is shared by turns;
  - a test that `contact_email` reaches no host but `api.crossref.org`;
  - a test that every discipline in `papers.json` has at least one catalog and a name.
- [ ] `docs/adr/README.md` registry row added

## References

- Owner's answers of 2026-12-12 and the catalog survey: #497–#502
- Acceptance scenarios: `docs/spec/behavior/research-papers.feature`
- [ADR-0010](0010-plugin-registry.md): the registry
- [ADR-0015](0015-combined-sources.md): combined sources
- [ADR-0017](0017-article-text.md): article text
- [ADR-0018](0018-semver-public-surfaces.md): public surfaces
- [ADR-0019](0019-untrusted-source-content.md): untrusted content
- [arXiv RSS](https://info.arxiv.org/help/rss.html) and
  [API terms of use](https://info.arxiv.org/help/api/tou.html)
- [Crossref REST API filters](https://crossref.org/documentation/retrieve-metadata/rest-api/rest-api-filters)
  and [access and limits](https://crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/)
- [HAL search API](https://api.archives-ouvertes.fr/docs/search)

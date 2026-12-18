# Feed collections

Daily Scout ships checked feed collections for fields beyond tech and business. Name
them in
`feed_collections`, alone, with the bundled default feeds, or with your own `feed_path`
file:

```json
{ "feed_collections": ["default", "health-ai", "veterinary"] }
```

- `default` is the 24 tech and business feeds Daily Scout reads when you set nothing.
- Collections are read in the order given, region by region; a feed in two of them is read
  once.
- `dailyscout check` refuses a collection Daily Scout does not ship, and lists those it does.
- Scoring against your [profile](../reference/configuration.md) still decides what reaches
  your digest and your knowledge base; a collection only decides what is read.

**Checked on 2026-12-17.** Every feed below was fetched that day with feedparser's own
User-Agent, the way Daily Scout fetches it, and returned items from the previous two
weeks,
with links. A feed that refused automated readers was left out, never worked around.
Publishers move and close feeds: a feed that stops answering is logged and skipped, and
a
later release replaces it.

## Health AI: `health-ai`

AI and digital health in healthcare: trade press with regional coverage, and open-access
research. 16 feeds.

| Feed | Region | Items carry | Note |
| --- | --- | --- | --- |
| [Health Tech World](https://htworld.co.uk/feed/) — UK and European health technology news | EMEA | Title and a summary (about 390 characters) |  |
| [Healthtech Digital](https://healthtechdigital.com/feed/) — UK digital health technology news | EMEA | Title and a summary (about 300 characters) |  |
| [ICT&health](https://www.icthealth.org/rss/news.xml) — European digital health news (international edition) | EMEA | Title and a summary (about 300 characters) |  |
| [Med-Tech Insights](https://med-techinsights.com/rss/) — UK medical technology and innovation news | EMEA | Title and a summary (about 320 characters) |  |
| [HIT Consultant](https://hitconsultant.net/feed/) — US health IT and digital health news, funding and deals | US/NORAM | Title and a summary (about 420 characters) |  |
| [Healthcare IT Today](https://www.healthcareittoday.com/feed/) — US healthcare IT news and commentary | US/NORAM | Title and a summary (about 350 characters) |  |
| [MedCity News](https://medcitynews.com/feed/) — US healthcare business, health tech and medtech news | US/NORAM | Title and a summary (about 330 characters) |  |
| [Healthcare Innovation](https://www.hcinnovationgroup.com/__rss/website-scheduled-content.xml?input=%7B%22sectionAlias%22%3A%22home%22%7D) — US health IT, data and care delivery news | US/NORAM | Title and a summary (about 180 characters) |  |
| [Canadian Healthcare Technology](https://www.canhealth.com/feed/) — Canadian health IT and digital health news | US/NORAM | Title and a summary (about 310 characters) |  |
| [Pulse+IT](https://www.pulseit.news/feed/) — Australian and New Zealand health IT news | APAC | Title and a summary (about 390 characters) |  |
| [HealthTechAsia](https://healthtechasia.co/feed/) — Asia-Pacific health technology news | APAC | Title and a summary (about 280 characters) |  |
| [Korea Biomedical Review](https://www.koreabiomed.com/rss/allArticle.xml) — Korean healthcare, biotech and health policy news | APAC | Title and a summary (about 300 characters) |  |
| [Express Healthcare](https://www.expresshealthcare.in/feed/) — Indian healthcare and health technology news | APAC | Title and a summary (Daily Scout keeps its first 500 characters) |  |
| [npj Digital Medicine](https://www.nature.com/npjdigitalmed.rss) — Open-access digital medicine research (Nature) | Global | Title and a summary (about 200 characters) | Research; dated only by `dc:date` |
| [Journal of Medical Internet Research](https://www.jmir.org/feed/atom) — Open-access digital health research | Global | Title and a summary (Daily Scout keeps its first 500 characters) | Research abstracts |
| [The Medical Futurist](https://medicalfuturist.com/feed) — Analysis of technology and AI in medicine | Global | Title and a summary (about 420 characters) | Posts a few times a month |

## Health regulation: `health-regulation`

Regulators and policy for medicines, medical devices, health data and AI, with
regulatory trade press. 15 feeds.

| Feed | Region | Items carry | Note |
| --- | --- | --- | --- |
| [European Medicines Agency](https://www.ema.europa.eu/en/news.xml) — EU medicines regulator news and press releases | EMEA | Title and a summary (about 170 characters) |  |
| [European Commission Public Health](https://health.ec.europa.eu/node/2/rss_en) — EU public health policy updates (DG SANTE) | EMEA | Title and a summary (about 80 characters) |  |
| [European Data Protection Supervisor](https://www.edps.europa.eu/feed/news_en) — EU data protection supervisor news | EMEA | Title and a summary (about 490 characters) |  |
| [European Data Protection Board](https://www.edpb.europa.eu/feed/news_en) — EU data protection guidance and GDPR enforcement news | EMEA | Title and a summary (Daily Scout keeps its first 500 characters) |  |
| [MHRA](https://www.gov.uk/government/organisations/medicines-and-healthcare-products-regulatory-agency.atom) — UK medicines and medical devices regulator activity on GOV.UK | EMEA | Title and a summary (about 130 characters) | All MHRA activity on GOV.UK; dated only by `<updated>` |
| [POLITICO Europe Health Care](https://www.politico.eu/section/health-care/feed/) — EU health policy news | EMEA | Title and a summary (about 110 characters) | Also carries some general EU policy |
| [FDA Press Releases](https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/press-releases/rss.xml) — US Food and Drug Administration press releases | US/NORAM | Title and a summary (about 220 characters) |  |
| [FDA MedWatch](https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/medwatch/rss.xml) — US safety alerts for drugs and medical devices | US/NORAM | Title and a summary (about 150 characters) |  |
| [MedTech Dive](https://www.medtechdive.com/feeds/news/) — Medical device industry and regulatory news | US/NORAM | Title and a summary (about 150 characters) |  |
| [KFF Health News](https://kffhealthnews.org/feed/) — US health policy journalism | US/NORAM | Title and a summary (about 190 characters) |  |
| [Health Canada](https://api.io.canada.ca/io-server/gc/news/en/v2?dept=departmentofhealth&sort=publishedDate&orderBy=desc&publishedDate%3E=2021-07-23&pick=50&format=atom&atomtitle=Health%20Canada) — Canadian federal health department and regulator news | US/NORAM | Title and a summary (about 250 characters) |  |
| [ETHealthworld Policy](https://health.economictimes.indiatimes.com/rss/policy) — Indian health policy and government news | APAC | Title and a summary (about 270 characters) |  |
| [Croakey Health Media](https://www.croakey.org/feed/) — Australian public health policy journalism | APAC | Title and a summary (about 240 characters) |  |
| [PMDA (Japan)](https://www.pmda.go.jp/rss_008.xml) — Japanese medicines and medical devices agency notices, in English | APAC | Title and link only | Notices in English; dated only by `dc:date` |
| [Health Policy Watch](https://healthpolicy-watch.news/feed/) — Global health policy news from Geneva | Global | Title and a summary (about 350 characters) |  |

## Veterinary medicine: `veterinary`

Veterinary medicine and companion-animal health: journals, trade press and animal-health
agencies. 15 feeds.

| Feed | Region | Items carry | Note |
| --- | --- | --- | --- |
| [Veterinary Record](https://bvajournals.onlinelibrary.wiley.com/feed/20427670/most-recent) — BVA's veterinary journal, research and news (Wiley) | EMEA | Title; the summary is only the journal citation |  |
| [Journal of Small Animal Practice](https://onlinelibrary.wiley.com/feed/17485827/most-recent) — Small animal clinical research (BSAVA, Wiley) | EMEA | Title; the summary is only the journal citation |  |
| [EMA Veterinary Medicines](https://www.ema.europa.eu/en/veterinary-medicine-new.xml) — EU assessment reports and opinions on veterinary medicines | EMEA | Title and a summary (about 130 characters) | Assessment reports; a few a month |
| [Animal and Plant Health Agency](https://www.gov.uk/government/organisations/animal-and-plant-health-agency.atom) — UK animal disease surveillance and guidance on GOV.UK | EMEA | Title and a summary (about 110 characters) | Dated only by `<updated>` |
| [Veterinary Medicines Directorate](https://www.gov.uk/government/organisations/veterinary-medicines-directorate.atom) — UK veterinary medicines regulator activity on GOV.UK | EMEA | Title and a summary (about 110 characters) | Dated only by `<updated>` |
| [Today's Veterinary Business](https://todaysveterinarybusiness.com/feed/) — US veterinary practice management and industry news | US/NORAM | Title and a summary (about 210 characters) |  |
| [Veterinary Practice News](https://www.veterinarypracticenews.com/feed/) — US veterinary clinical and industry news | US/NORAM | Title and a summary (about 170 characters) |  |
| [Petfood Industry](https://www.petfoodindustry.com/rss) — Pet food industry, nutrition and regulation news | US/NORAM | Title and a summary (about 120 characters) | Industry and regulation of pet food |
| [Today's Veterinary Practice](https://todaysveterinarypractice.com/feed/) — Clinical articles for companion animal veterinarians (NAVC) | US/NORAM | Title and a summary (about 240 characters) | Posts a few times a month |
| [Vet Practice Magazine](https://www.vetpracticemag.com.au/feed/) — Australian veterinary practice news | APAC | Title and a summary (about 490 characters) |  |
| [Australian Veterinary Journal](https://onlinelibrary.wiley.com/feed/17510813/most-recent) — Australian Veterinary Association journal (Wiley) | APAC | Title; the summary is only the journal citation |  |
| [Pashudhan Praharee](https://www.pashudhanpraharee.com/feed/) — Indian livestock and veterinary news | APAC | Title and a summary (Daily Scout keeps its first 500 characters) | Mostly livestock |
| [World Organisation for Animal Health](https://www.woah.org/en/feed/) — International animal health news | Global | Title and a summary (Daily Scout keeps its first 500 characters) |  |
| [Frontiers in Veterinary Science](https://www.frontiersin.org/journals/veterinary-science/rss) — Open-access veterinary research | Global | Title and a summary (Daily Scout keeps its first 500 characters) |  |
| [BMC Veterinary Research](https://link.springer.com/search.rss?facet-journal-id=12917&sortOrder=newestFirst) — Open-access veterinary research (Springer Nature) | Global | Title and a summary (Daily Scout keeps its first 500 characters) |  |

## Left out, and why

Many well-known sources could not be included on 2026-12-17:

- **Behind a bot wall** (HTTP 403 or a challenge page to automated readers): Healthcare IT
  News and its regional editions, MobiHealthNews, Digital Health (UK), Fierce Biotech, AI in
  Healthcare, MassDevice, Euractiv, VIN News, AVMA News, MDPI's *Veterinary Sciences* and
  *Animals*.
- **No feed offered:** Vet Times, Veterinary Ireland Journal, MRCVS, BVA and RCVS news, the EU
  AI Office and the Commission's digital-strategy news, Korea's MFDS.
- **Not usable as published:** Fierce Healthcare (dates feedparser cannot read), dvm360
  (titles wrapped in raw CDATA, no summaries), WHO news (no new items for two months),
  STAT Health Tech (mostly paywalled), Australia's TGA (did not answer).

To read one of them anyway, add a feed you can reach to your own `feed_path` file; see
[Configuration](../reference/configuration.md).

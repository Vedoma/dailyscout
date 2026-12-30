# Spec Version Log

> This file tracks the canonical version of the Technical Specification.
> Every accepted change to `docs/spec/technical-spec.md` or `docs/product/prd.md` must be logged here.
> **Never silently edit an accepted spec.** Use the amendment process below.

---

## Current Version

| Field | Value |
|-------|-------|
| **Spec Version** | 1.146 |
| **Status** | Draft |
| **Last Updated** | 2026-12-30 |
| **Spec Owner** | Vedoma |

---

## Amendment Process

When a requirement changes after the spec has been accepted, do it through a change (see
[`docs/changes/`](./docs/changes/)) - never edit the accepted spec silently. Delivering a
change folds its delta into the spec and records the amendment here:

1. Add a new row to the **Changelog** table below (reference the `CHANGE-NNNN` it came from)
2. Update the version number (`MAJOR.MINOR` — minor for additions/clarifications, major for breaking changes)
3. In the spec document, mark the changed section with `<!-- AMENDED: AMEND-ID -->` above it
4. Update `Current Version` table above
5. List all backlog tasks affected in the amendment entry
6. Move the delivered `docs/changes/CHANGE-NNNN/` to `docs/changes/archive/`

---

## Changelog

| Version | Amendment ID | Date | Author | Summary | Affected Tasks |
|---------|-------------|------|--------|---------|---------------|
| 1.0 | — | 2026-09-07 | Vedoma | Brownfield baseline of the shipped v0.4.0 system (#128) | — |
| 1.1 | AMEND-2026-09-12-01 | 2026-09-12 | Vedoma | CHANGE-0001 delivered: adapter registry replaces hard-coded dispatch; configuration validation added | TASK-001 … TASK-007, TASK-014 |
| 1.2 | AMEND-2026-09-16-01 | 2026-09-16 | Vedoma | CHANGE-0002 delivered: articles persist across runs, with retention | TASK-008 … TASK-013, TASK-015 |
| 1.3 | AMEND-2026-09-16-02 | 2026-09-16 | Vedoma | CHANGE-0003 delivered: period reports over stored history | TASK-016 … TASK-019 |
| 1.4 | AMEND-2026-11-27-01 | 2026-11-27 | Vedoma | Factual correction to §9: two open questions resolved by #143 | — |
| 1.5 | AMEND-2026-11-27-02 | 2026-11-27 | Vedoma | Default config path is the working directory; stale key count corrected | — |
| 1.6 | AMEND-2026-11-27-03 | 2026-11-27 | Vedoma | §9: four documentation divergences resolved | — |
| 1.7 | AMEND-2026-11-27-04 | 2026-11-27 | Vedoma | CHANGE-0004 delivered: reader profile, neutral default, reasoning in reports | TASK-020 … TASK-024 |
| 1.8 | AMEND-2026-11-27-05 | 2026-11-27 | Vedoma | Feed downloads bounded (NFR-001); SMTP timeout gap recorded | — |
| 1.9 | AMEND-2026-11-27-06 | 2026-11-27 | Vedoma | SMTP connection has a timeout (NFR-001); Gemini timeout gap recorded | — |
| 1.10 | AMEND-2026-11-27-07 | 2026-11-27 | Vedoma | Gemini requests have a timeout; NFR-001 met | — |
| 1.11 | AMEND-2026-11-27-08 | 2026-11-27 | Vedoma | Accuracy pass over technical-spec, api-contracts and data-model; seven defects recorded in §9 | — |
| 1.12 | AMEND-2026-11-27-09 | 2026-11-27 | Vedoma | A named config file must exist (#188) | — |
| 1.13 | AMEND-2026-11-27-10 | 2026-11-27 | Vedoma | A delivery that cannot be recorded is reported, not a traceback (#190) | — |
| 1.14 | AMEND-2026-11-27-11 | 2026-11-27 | Vedoma | `feed_path` checked at load; a missing optional SDK is handled (#190) | — |
| 1.15 | AMEND-2026-11-27-12 | 2026-11-27 | Vedoma | `report` handles invalid JSON and an unknown store; #190 complete | — |
| 1.16 | AMEND-2026-11-27-13 | 2026-11-27 | Vedoma | `check` resolves `store` and reports every problem in one run (#189) | — |
| 1.17 | AMEND-2026-11-27-14 | 2026-11-27 | Vedoma | Digest renders unexpected categories under *Other* (#196) | — |
| 1.18 | AMEND-2026-11-27-15 | 2026-11-27 | Vedoma | SMTP uses implicit TLS on port 465 (#198) | — |
| 1.19 | AMEND-2026-11-27-16 | 2026-11-27 | Vedoma | Redundant `e2e` CI job and its unused secrets removed (#200) | — |
| 1.20 | AMEND-2026-11-27-17 | 2026-11-27 | Vedoma | Slack footer credits Daily Scout, not Claude (#202) | — |
| 1.21 | AMEND-2026-11-28-01 | 2026-11-28 | Vedoma | Prompts omitting article URLs accepted as a known limitation (#210) | — |
| 1.22 | AMEND-2026-11-28-02 | 2026-11-28 | Vedoma | CHANGE-0005, first slice: Hacker News settings in defaults and schema | TASK-025 |
| 1.23 | AMEND-2026-11-28-03 | 2026-11-28 | Vedoma | CHANGE-0005, second slice: the `hackernews` source adapter | TASK-026 |
| 1.24 | AMEND-2026-11-28-04 | 2026-11-28 | Vedoma | CHANGE-0005 delivered: Hacker News as a source; spec audited | TASK-025 … TASK-028 |
| 1.25 | AMEND-2026-11-28-05 | 2026-11-28 | Vedoma | CHANGE-0006, first slice: `source` accepts a list, validated and resolved by `check` | TASK-029 |
| 1.26 | AMEND-2026-11-28-06 | 2026-11-28 | Vedoma | CHANGE-0006, second slice: a `source` list is served by `CombinedSource` | TASK-030 |
| 1.27 | AMEND-2026-11-28-07 | 2026-11-28 | Vedoma | CHANGE-0006 delivered: several sources in one run; spec audited | TASK-029 … TASK-032 |
| 1.28 | AMEND-2026-11-28-08 | 2026-11-28 | Vedoma | Bundled feed file repaired: 24 feeds, all answering (#229) | — |
| 1.29 | AMEND-2026-11-28-09 | 2026-11-28 | Vedoma | CHANGE-0007, first slice: article-text settings and the `fulltext` extra | TASK-033 |
| 1.30 | AMEND-2026-11-28-10 | 2026-11-28 | Vedoma | CHANGE-0007, second slice: summaries from fetched article text | TASK-034, TASK-035 |
| 1.31 | AMEND-2026-11-28-11 | 2026-11-28 | Vedoma | CHANGE-0007 delivered: summaries from the article's own text; spec audited; M4 complete | TASK-033 … TASK-037 |
| 1.32 | AMEND-2026-11-29-01 | 2026-11-29 | Vedoma | api-contracts §5: the CLI, configuration schema and adapter interfaces follow SemVer from 0.5.0 (ADR-0018, #248) | — |
| 1.33 | AMEND-2026-11-29-02 | 2026-11-29 | Vedoma | Model answers are validated before they are applied (ADR-0019, #251) | — |
| 1.34 | AMEND-2026-11-29-03 | 2026-11-29 | Vedoma | Untrusted text is escaped on every output; only http(s) links are live (ADR-0019, #252) | — |
| 1.35 | AMEND-2026-11-29-04 | 2026-11-29 | Vedoma | Articles reach the model as escaped, numbered elements under a data notice; §5 records the mitigations (ADR-0019) | — |
| 1.36 | AMEND-2026-11-29-05 | 2026-11-29 | Vedoma | Each run logs its duration and its model calls and tokens per model (ADR-0020, #258) | — |
| 1.37 | AMEND-2026-11-29-06 | 2026-11-29 | Vedoma | PRD Objective 3 gains a measurement method and target; brief Q1 resolved (ADR-0021, #261) | — |
| 1.38 | AMEND-2026-11-29-07 | 2026-11-29 | Vedoma | Brief outcome 3 cites its measurement (ADR-0021, #264) | — |
| 1.39 | AMEND-2026-11-29-08 | 2026-11-29 | Vedoma | data-model §4: `category` is a string by design (ADR-0022, #266) | — |
| 1.40 | AMEND-2026-11-30-01 | 2026-11-30 | Vedoma | CHANGE-0008, first slice: the knowledge-base settings in the defaults and schema (ADR-0023, #280) | TASK-038 |
| 1.41 | AMEND-2026-11-30-02 | 2026-11-30 | Vedoma | CHANGE-0008, second slice: store schema version 2 with the knowledge-base tables, never pruned (ADR-0023, #284) | TASK-039 |
| 1.42 | AMEND-2026-11-30-03 | 2026-11-30 | Vedoma | CHANGE-0008, third slice: `LLMAdapter.extract_mentions` on the four built-in adapters (ADR-0023, #286) | TASK-040 |
| 1.43 | AMEND-2026-11-30-04 | 2026-11-30 | Vedoma | CHANGE-0008, fourth slice: the deterministic knowledge-base renderer (ADR-0023, #288) | TASK-041 |
| 1.44 | AMEND-2026-11-30-05 | 2026-11-30 | Vedoma | CHANGE-0008, fifth slice: `dailyscout kb build` (ADR-0023, #290) | TASK-042 |
| 1.45 | AMEND-2026-11-30-06 | 2026-11-30 | Vedoma | CHANGE-0008 delivered: the knowledge base; spec audited; PRD NFR-009 records the exception; M5 met in code (#294) | TASK-038 … TASK-044 |
| 1.46 | AMEND-2026-12-01-01 | 2026-12-01 | Vedoma | CHANGE-0009, first slice: `kb_ask_max_articles` in the defaults and schema | TASK-045 |
| 1.47 | AMEND-2026-12-01-02 | 2026-12-01 | Vedoma | CHANGE-0009: `ArticleStore.kb_article_texts` | TASK-046 |
| 1.48 | AMEND-2026-12-01-03 | 2026-12-01 | Vedoma | CHANGE-0009: selection of the articles for a question | TASK-047 |
| 1.49 | AMEND-2026-12-01-04 | 2026-12-01 | Vedoma | CHANGE-0009: `answer_question`, its prompt and validation | TASK-048 |
| 1.50 | AMEND-2026-12-01-05 | 2026-12-01 | Vedoma | CHANGE-0009: `dailyscout kb ask` | TASK-049 |
| 1.51 | AMEND-2026-12-01-06 | 2026-12-01 | Vedoma | CHANGE-0009: the optional `mcp` extra | TASK-050 |
| 1.52 | AMEND-2026-12-01-07 | 2026-12-01 | Vedoma | CHANGE-0009: `dailyscout kb serve`, the read-only MCP server | TASK-051 |
| 1.53 | AMEND-2026-12-01-08 | 2026-12-01 | Vedoma | CHANGE-0009 delivered: asking the knowledge base; spec audited; M6 met in code (#318) | TASK-045 … TASK-053 |
| 1.54 | AMEND-2026-12-03-01 | 2026-12-03 | Vedoma | CHANGE-0010, first slice: the schedule settings in the defaults and schema | TASK-054 |
| 1.55 | AMEND-2026-12-03-02 | 2026-12-03 | Vedoma | CHANGE-0010, second slice: when a delivery is due | TASK-055 |
| 1.56 | AMEND-2026-12-03-03 | 2026-12-03 | Vedoma | CHANGE-0010, third slice: collected articles and the delivery log (schema version 3) | TASK-056 |
| 1.57 | AMEND-2026-12-03-04 | 2026-12-03 | Vedoma | CHANGE-0010, fourth slice: period titles on the delivery adapters | TASK-057 |
| 1.58 | AMEND-2026-12-03-05 | 2026-12-03 | Vedoma | CHANGE-0010, fifth slice: collecting every run and delivering when due | TASK-058 |
| 1.59 | AMEND-2026-12-03-06 | 2026-12-03 | Vedoma | CHANGE-0010, sixth slice: `check` shows the schedule and the next delivery | TASK-059 |
| 1.60 | AMEND-2026-12-03-07 | 2026-12-03 | Vedoma | CHANGE-0010, seventh slice: reports cover collected articles | TASK-060 |
| 1.61 | AMEND-2026-12-03-08 | 2026-12-03 | Vedoma | CHANGE-0010 delivered: collect every run, deliver on a schedule; spec audited | TASK-054 … TASK-062 |
| 1.62 | AMEND-2026-12-04-01 | 2026-12-04 | Vedoma | CHANGE-0011, first slice: `prices`, validated; `check` names unpriced models | TASK-063 |
| 1.63 | AMEND-2026-12-04-02 | 2026-12-04 | Vedoma | CHANGE-0011, second slice: each command logs its cost | TASK-064 |
| 1.64 | AMEND-2026-12-04-03 | 2026-12-04 | Vedoma | CHANGE-0011, third slice: the usage ledger (schema version 4) | TASK-065 |
| 1.65 | AMEND-2026-12-04-04 | 2026-12-04 | Vedoma | CHANGE-0011, fourth slice: `dailyscout cost` | TASK-066 |
| 1.66 | AMEND-2026-12-04-05 | 2026-12-04 | Vedoma | CHANGE-0011 delivered: what Daily Scout costs; spec audited; M7 met in code | TASK-063 … TASK-068 |
| 1.67 | AMEND-2026-12-04-06 | 2026-12-04 | Vedoma | CHANGE-0012, first slice: feed content as article text | TASK-069 |
| 1.68 | AMEND-2026-12-04-07 | 2026-12-04 | Vedoma | CHANGE-0012, second slice: stored text (schema version 5) and a one-year retention default | TASK-070 |
| 1.69 | AMEND-2026-12-04-08 | 2026-12-04 | Vedoma | CHANGE-0012, third slice: `report --with-text` | TASK-071 |
| 1.70 | AMEND-2026-12-04-09 | 2026-12-04 | Vedoma | CHANGE-0012, fourth slice: paid Substack posts with the reader's login | TASK-072 |
| 1.71 | AMEND-2026-12-04-10 | 2026-12-04 | Vedoma | CHANGE-0012, fifth slice: the YouTube settings | TASK-073 |
| 1.72 | AMEND-2026-12-04-11 | 2026-12-04 | Vedoma | CHANGE-0012, sixth slice: `describe_video` on the Gemini adapter | TASK-074 |
| 1.73 | AMEND-2026-12-04-12 | 2026-12-04 | Vedoma | CHANGE-0012, seventh slice: watching relevant videos | TASK-075 |
| 1.74 | AMEND-2026-12-04-13 | 2026-12-04 | Vedoma | CHANGE-0012, eighth slice: `dailyscout discover` | TASK-076 |
| 1.75 | AMEND-2026-12-04-14 | 2026-12-04 | Vedoma | CHANGE-0012 delivered: Substack, YouTube and blogs; spec audited; M8 met in code | TASK-069 … TASK-078 |
| 1.76 | AMEND-2026-12-04-15 | 2026-12-04 | Vedoma | CHANGE-0013, first slice: the X settings and source prices | TASK-079 |
| 1.77 | AMEND-2026-12-04-16 | 2026-12-04 | Vedoma | CHANGE-0013, second slice: what a paid source spends, counted, priced and capped (schema version 6) | TASK-080 |
| 1.78 | AMEND-2026-12-04-17 | 2026-12-04 | Vedoma | CHANGE-0013, third slice: the X source | TASK-081 |
| 1.79 | AMEND-2026-12-04-18 | 2026-12-04 | Vedoma | CHANGE-0013, fourth slice: `discover` looks up X accounts | TASK-082 |
| 1.80 | AMEND-2026-12-04-19 | 2026-12-04 | Vedoma | CHANGE-0013 delivered: X as a source; spec audited; M9 met in code | TASK-079 … TASK-084 |
| 1.81 | AMEND-2026-12-06-01 | 2026-12-06 | Vedoma | api-contracts §5: the package version is 0.5.0, the first release under ADR-0018 | — |
| 1.82 | AMEND-2026-12-08-01 | 2026-12-08 | Vedoma | Known-defects table: the sdist is an allowlist | — |
| 1.83 | AMEND-2026-12-09-01 | 2026-12-09 | Vedoma | api-contracts §5: the package version is 0.5.1 | — |
| 1.84 | AMEND-2026-12-09-02 | 2026-12-09 | Vedoma | CHANGE-0014, first slice: reading the community price list and matching models | TASK-085 |
| 1.85 | AMEND-2026-12-09-03 | 2026-12-09 | Vedoma | CHANGE-0014, second slice: `dailyscout prices suggest` | TASK-086 |
| 1.86 | AMEND-2026-12-09-04 | 2026-12-09 | Vedoma | CHANGE-0014 delivered: suggested prices; spec audited; M10 met in code | TASK-085 … TASK-088 |
| 1.87 | AMEND-2026-12-09-05 | 2026-12-09 | Vedoma | §1.2: CI tests Python 3.11 to 3.14 | — |
| 1.88 | AMEND-2026-12-10-01 | 2026-12-10 | Vedoma | §2.1 `discover`: YouTube hosts are matched exactly | — |
| 1.89 | AMEND-2026-12-10-02 | 2026-12-10 | Vedoma | LiteLLM's per-call INFO logs kept out of stdout and the run log (#454) | — |
| 1.90 | AMEND-2026-12-10-03 | 2026-12-10 | Vedoma | Dependency floors raised past known vulnerabilities: requests >=2.33, litellm >=1.95 (#458) | — |
| 1.91 | AMEND-2026-12-10-04 | 2026-12-10 | Vedoma | api-contracts §5: the package version is 0.6.0 | — |
| 1.92 | AMEND-2026-12-10-05 | 2026-12-10 | Vedoma | §6: the Docker image installs exactly uv.lock, hash-checked (#478) | — |
| 1.93 | AMEND-2026-12-10-06 | 2026-12-10 | Vedoma | §1.2: the CI matrix covers Python 3.11 to 3.15 (480) | — |
| 1.94 | AMEND-2026-12-10-07 | 2026-12-10 | Vedoma | §6: the Docker image runs unprivileged and keeps its data on /data (#482) | — |
| 1.95 | AMEND-2026-12-11-01 | 2026-12-11 | Vedoma | api-contracts §5: the package version is 0.6.1 | — |
| 1.96 | AMEND-2026-12-11-02 | 2026-12-11 | Vedoma | §2.5, §2.6: the digest is headed by Daily Scout; Slack footer "Reported by Daily Scout" (CHANGE-0015) | TASK-089, TASK-090 |
| 1.97 | AMEND-2026-12-12-01 | 2026-12-12 | Vedoma | api-contracts §5: the package version is 0.6.2 | — |
| 1.98 | AMEND-2026-12-12-02 | 2026-12-12 | Vedoma | CHANGE-0016, first slice: the catalog of disciplines for research papers | TASK-091 |
| 1.99 | AMEND-2026-12-12-03 | 2026-12-12 | Vedoma | CHANGE-0016, second slice: the `papers` settings | TASK-092 |
| 1.100 | AMEND-2026-12-12-04 | 2026-12-12 | Vedoma | CHANGE-0016, third slice: the `papers` source | TASK-093 |
| 1.101 | AMEND-2026-12-12-05 | 2026-12-12 | Vedoma | CHANGE-0016, fourth slice: the papers bound and each catalog's limits | TASK-094 |
| 1.102 | AMEND-2026-12-12-06 | 2026-12-12 | Vedoma | CHANGE-0016 delivered: research papers as a source; spec audited; M11 met in code | TASK-091 … TASK-096 |
| 1.103 | AMEND-2026-12-14-01 | 2026-12-14 | Vedoma | api-contracts §5: the package version is 0.7.0 | — |
| 1.104 | AMEND-2026-12-17-01 | 2026-12-17 | Vedoma | CHANGE-0017, first slice: store schema 7 — kept articles, topics and places | TASK-097 |
| 1.105 | AMEND-2026-12-17-02 | 2026-12-17 | Vedoma | CHANGE-0017, second slice: topics, places and areas | TASK-099 |
| 1.106 | AMEND-2026-12-17-03 | 2026-12-17 | Vedoma | CHANGE-0017, third slice: `kb_scope` — daily runs keep, builds extract kept articles | TASK-098 |
| 1.107 | AMEND-2026-12-17-04 | 2026-12-17 | Vedoma | CHANGE-0017, fourth slice: topic and area pages | TASK-100 |
| 1.108 | AMEND-2026-12-17-05 | 2026-12-17 | Vedoma | CHANGE-0017, fifth slice: `kb trends` and the MCP `trends` tool | TASK-101 |
| 1.109 | AMEND-2026-12-17-06 | 2026-12-17 | Vedoma | CHANGE-0017, sixth slice: planning the question | TASK-102 |
| 1.110 | AMEND-2026-12-17-07 | 2026-12-17 | Vedoma | CHANGE-0017, seventh slice: planned selection and figures | TASK-103 |
| 1.111 | AMEND-2026-12-17-08 | 2026-12-17 | Vedoma | CHANGE-0017, eighth slice: sections and suggestions | TASK-104 |
| 1.112 | AMEND-2026-12-17-09 | 2026-12-17 | Vedoma | CHANGE-0017, ninth slice: feed items dated by their update time | TASK-108 |
| 1.113 | AMEND-2026-12-17-10 | 2026-12-17 | Vedoma | CHANGE-0017, tenth slice: feed collections | TASK-105 |
| 1.114 | AMEND-2026-12-17-11 | 2026-12-17 | Vedoma | CHANGE-0017, eleventh slice: the health-AI, health-regulation and veterinary collections | TASK-106 |
| 1.115 | AMEND-2026-12-18-01 | 2026-12-18 | Vedoma | CHANGE-0017 delivered: a research assistant; spec audited; M12 met in code | TASK-097 … TASK-109 |
| 1.116 | AMEND-2026-12-18-02 | 2026-12-18 | Vedoma | api-contracts §5: the package version is 0.8.0 | — |
| 1.117 | AMEND-2026-12-18-03 | 2026-12-18 | Vedoma | api-contracts §5: the package version is 0.8.1 | — |
| 1.118 | AMEND-2026-12-25-01 | 2026-12-25 | Vedoma | CHANGE-0018, first slice: store schema 8, impacts, coverage and scored links | TASK-110 |
| 1.119 | AMEND-2026-12-25-02 | 2026-12-25 | Vedoma | CHANGE-0018, second slice: the `stakes` setting | TASK-111 |
| 1.120 | AMEND-2026-12-25-03 | 2026-12-25 | Vedoma | CHANGE-0018, third slice: scoring marks the stakes an article may concern | TASK-112 |
| 1.121 | AMEND-2026-12-25-04 | 2026-12-25 | Vedoma | CHANGE-0018, fourth slice: `assess_impact` and the evidence check | TASK-113 |
| 1.122 | AMEND-2026-12-25-05 | 2026-12-25 | Vedoma | CHANGE-0018, fifth slice: a run judges marked articles and records impacts | TASK-114 |
| 1.123 | AMEND-2026-12-27-01 | 2026-12-27 | Vedoma | A webhook's address never reaches the log (GHSA-vhp9-g67x-pjx8) | — |
| 1.124 | AMEND-2026-12-27-02 | 2026-12-27 | Vedoma | api-contracts §5: the package version is 0.8.2 | — |
| 1.125 | AMEND-2026-12-27-03 | 2026-12-27 | Vedoma | CHANGE-0018, sixth slice: briefings in the four delivery adapters | TASK-115 |
| 1.126 | AMEND-2026-12-27-04 | 2026-12-27 | Vedoma | CHANGE-0018, seventh slice: a digest opens with the impacts not told yet | TASK-116 |
| 1.127 | AMEND-2026-12-29-01 | 2026-12-29 | Vedoma | Current default models, and tool calls on models that cannot be forced (#616, #617, #618) | — |
| 1.128 | AMEND-2026-12-29-02 | 2026-12-29 | Vedoma | api-contracts §5: the package version is 0.8.3 | — |
| 1.129 | AMEND-2026-12-29-03 | 2026-12-29 | Vedoma | CHANGE-0018, eighth slice: alerts | TASK-117 |
| 1.130 | AMEND-2026-12-29-04 | 2026-12-29 | Vedoma | CHANGE-0018, ninth slice: the `once-daily` schedule | TASK-118 |
| 1.131 | AMEND-2026-12-29-05 | 2026-12-29 | Vedoma | CHANGE-0018, tenth slice: an article is not scored twice | TASK-119 |
| 1.132 | AMEND-2026-12-29-06 | 2026-12-29 | Vedoma | CHANGE-0018, eleventh slice: sources report what answered | TASK-120 |
| 1.133 | AMEND-2026-12-29-07 | 2026-12-29 | Vedoma | CHANGE-0018, twelfth slice: the coverage statement and the quiet note | TASK-121 |
| 1.134 | AMEND-2026-12-29-08 | 2026-12-29 | Vedoma | CHANGE-0018, thirteenth slice: `dailyscout impact` | TASK-122 |
| 1.135 | AMEND-2026-12-29-09 | 2026-12-29 | Vedoma | CHANGE-0018, fourteenth slice: stakes in the knowledge base | TASK-123 |
| 1.136 | AMEND-2026-12-29-10 | 2026-12-29 | Vedoma | CHANGE-0018, fifteenth slice: the MCP `impact` tool | TASK-124 |
| 1.137 | AMEND-2026-12-29-11 | 2026-12-29 | Vedoma | CHANGE-0018, sixteenth slice: measuring impact judgements | TASK-125 |
| 1.138 | AMEND-2026-12-30-01 | 2026-12-30 | Vedoma | Impacts, alerts and the statement corrected after a review of M13 (#632) | — |
| 1.139 | AMEND-2026-12-30-02 | 2026-12-30 | Vedoma | CHANGE-0018 delivered: impact on what the reader has at stake; spec audited; M13 met in code | TASK-110 … TASK-127 |
| 1.140 | AMEND-2026-12-30-03 | 2026-12-30 | Vedoma | api-contracts §5: the package version is 0.9.0 | — |
| 1.141 | AMEND-2026-12-30-04 | 2026-12-30 | Vedoma | How well `kb ask` cites is measured by hand (ADR-0037, #642) | — |
| 1.142 | AMEND-2026-12-30-05 | 2026-12-30 | Vedoma | api-contracts §5: the package version is 0.9.1 | — |
| 1.143 | AMEND-2026-12-30-06 | 2026-12-30 | Vedoma | A malformed link no longer stops a digest (#652) | — |
| 1.144 | AMEND-2026-12-30-07 | 2026-12-30 | Vedoma | Broken markup no longer costs a feed on older Python (#653) | — |
| 1.145 | AMEND-2026-12-30-08 | 2026-12-30 | Vedoma | Untrusted input is tested at random | — |
| 1.146 | AMEND-2026-12-30-09 | 2026-12-30 | Vedoma | api-contracts §5: the package version is 0.9.2 | — |

### AMEND-2026-12-30-09

- **Version bump:** 1.145 → 1.146
- **Change:** api-contracts §5 names the current package version; it is now `0.9.2`, a patch
  release under ADR-0018: no public surface changes.
- **Affected tasks:** —

### AMEND-2026-12-30-08

- **Version bump:** 1.144 → 1.145
- **Change:** §1.2: Hypothesis joins the test tools, as a development dependency. §2.5: the mail links to
  the address that was checked, without the space around it. §2.1: `discover` offers no address
  without a host.
- **Affected tasks:** —

### AMEND-2026-12-30-07

- **Version bump:** 1.143 → 1.144
- **Change:** §2.3: an item's HTML is read by a parser that skips a declaration it does not know.
  Python's own raised for it until 3.11.14, 3.12.12 and 3.13.4, and the rest of the feed was lost.
- **Affected tasks:** —

### AMEND-2026-12-30-06

- **Version bump:** 1.142 → 1.143
- **Change:** §2.5: a link that is no valid address is treated as no web link, in every renderer, in
  `discover`, and wherever a link's host is looked at. It used to raise.
- **Affected tasks:** —

### AMEND-2026-12-30-05

- **Version bump:** 1.141 → 1.142
- **Change:** api-contracts §5 names the current package version; it is now `0.9.1`, a patch
  release under ADR-0018: no public surface changes.
- **Affected tasks:** —

### AMEND-2026-12-30-04

- **Version bump:** 1.140 → 1.141
- **Change:** §2.8 names the opt-in evaluation of citation support: its fixture, metrics, checked judge
  and exit codes. §2.4: the built-in adapters make every tool call through one internal
  method. PRD §1 gains the objective, with no target until a first result is recorded.
- **Affected tasks:** —

### AMEND-2026-12-30-03

- **Version bump:** 1.139 → 1.140
- **Change:** api-contracts §5 names the current package version; it is now `0.9.0`, a minor
  release under ADR-0018 that adds to the public surfaces and breaks none.
- **Affected tasks:** —

### AMEND-2026-12-30-02

- **Version bump:** 1.138 → 1.139
- **Change:** CHANGE-0018 folded in and archived. Audited against the running code: §1 and its
  diagram gain impact, alerts and `once-daily`; §1.2 the `openai` floor; §3.2 the methods this
  change added; §2.3, §4.3 and data-model §1, §3 and §5 say *any schedule but `daily`* where
  they said weekly or monthly. api-contracts §3.1 names all four sources. PRD §3.6: US-012 is
  delivered.
- **Affected tasks:** TASK-110 … TASK-127

### AMEND-2026-12-30-01

- **Version bump:** 1.137 → 1.138
- **Change:** An independent review before the release found 12 defects (#632). §2.4: a direct
  impact that a possible one foretold is linked to it, a quote may be copied with the prompt's
  escapes, and no rejected answer is logged in a call that describes stakes. §2.5: at most 10
  reports are listed under an impact. §2.6: what is recorded of an article told, how a period in
  which nothing could be judged is reported, and figures that count an article once. §2.3: the
  names of catalogs read for several disciplines. api-contracts §1 names the MCP field
  `other_reports`; data-model §1 `replaces`.
- **Affected tasks:** —

### AMEND-2026-12-29-11

- **Version bump:** 1.136 → 1.137
- **Change:** CHANGE-0018, sixteenth slice (ADR-0034, Compliance). §2.4: how the quality of impact
  judgements is measured, by hand, with `scripts/eval_impact.py`.
- **Affected tasks:** TASK-125

### AMEND-2026-12-29-10

- **Version bump:** 1.135 → 1.136
- **Change:** CHANGE-0018, fifteenth slice (ADR-0036, In the knowledge base and for agents). §2.8
  and api-contracts §1: the fifth MCP tool, `impact`.
- **Affected tasks:** TASK-124

### AMEND-2026-12-29-09

- **Version bump:** 1.134 → 1.135
- **Change:** CHANGE-0018, fourteenth slice (ADR-0036, In the knowledge base and for agents). §2.8:
  a page per stake with a recorded impact, and questions that name a stake. Settled here: a
  stake that has ended widens the search but is not sent to a model, as ADR-0034 says of every
  call; and a question that names a stake keeps `--verbose` from logging whole requests, as a run
  with stakes does.
- **Affected tasks:** TASK-123

### AMEND-2026-12-29-08

- **Version bump:** 1.133 → 1.134
- **Change:** CHANGE-0018, thirteenth slice (ADR-0036, Impact on request). §2.1 and api-contracts
  §1: the `impact` command. Settled here: a later report whose event is older than the window is
  shown on its own, and `--near-misses` replaces the list of impacts.
- **Affected tasks:** TASK-122

### AMEND-2026-12-29-07

- **Version bump:** 1.132 → 1.133
- **Change:** CHANGE-0018, twelfth slice (ADR-0036, What a run records; The coverage statement; The
  quiet note; Exit codes). §2.2: `quiet_note`. §2.6: what a run records, what every digest says
  was checked, the note in place of an empty digest, and when a run has failed. api-contracts §1:
  exit codes and the dry run's lines; §2: `quiet_note`. Settled here: the statement counts new
  articles, because hourly runs read the same items again and again; it claims no time before the
  first recorded run; and after an alert the note says so instead of calling the period quiet.
- **Affected tasks:** TASK-121

### AMEND-2026-12-29-06

- **Version bump:** 1.131 → 1.132
- **Change:** CHANGE-0018, eleventh slice (ADR-0036, What a source reports). §2.3: what each source
  reports after a fetch, and when it counts as having answered. api-contracts §3.1: `checks`.
  Settled here: an X account left unread for lack of budget did not answer, and the reason kept
  for a feed never holds its address.
- **Affected tasks:** TASK-120

### AMEND-2026-12-29-05

- **Version bump:** 1.130 → 1.131
- **Change:** CHANGE-0018, tenth slice (ADR-0035, An article is not scored twice). §2.6: which
  articles a run remembers as irrelevant, and what makes it score them afresh. Beyond the ADR,
  which names only unmarked articles: one marked for a stake is remembered as well once it has
  been judged, since scoring it again could change nothing.
- **Affected tasks:** TASK-119

### AMEND-2026-12-29-04

- **Version bump:** 1.129 → 1.130
- **Change:** CHANGE-0018, ninth slice (ADR-0035, One digest a day from frequent runs). §2.2 and
  §2.6: `delivery_schedule: "once-daily"` and `delivery_hour`; api-contracts §2 the same. Settled
  here: the digest is titled like a daily one, unless missed runs made it cover more than a
  day, when the title names the days.
- **Affected tasks:** TASK-118

### AMEND-2026-12-29-03

- **Version bump:** 1.128 → 1.129
- **Change:** CHANGE-0018, eighth slice (ADR-0035, What interrupts; The limit; Told once, never
  lost; Preview). §2.2: `alerts`. §2.6: what is sent at once, how many, where, and what happens
  when it is refused. api-contracts §1: the dry run's lines and the exit codes; §2: `alerts`.
  Settled here, since the ADR leaves it open: an impact held back by the limit is sent as an
  alert once there is room again, if no digest came first; and a refused alert is carried by a
  digest of the same run.
- **Affected tasks:** TASK-117

### AMEND-2026-12-29-02

- **Version bump:** 1.127 → 1.128
- **Change:** api-contracts §5 names the current package version; it is now `0.8.3`, a patch
  release under ADR-0018 that breaks no covered surface.
- **Affected tasks:** none

### AMEND-2026-12-29-01

- **Version bump:** 1.124 → 1.127
- **Change:** technical-spec §2.2 and §2.4: each provider has its own default model, a
  current one; a model that refuses a forced tool call is asked for it; the OpenAI adapter
  uses the Responses API, unstored; a run whose model scored nothing says so; Gemini's
  thinking tokens count as output. §7: LiteLLM's second download is off. api-contracts §2:
  the default of `model`. Numbers 1.125 and 1.126 belong to amendments on `develop` that
  0.8.3 does not include.
- **Affected tasks:** none

### AMEND-2026-12-27-04

- **Version bump:** 1.125 → 1.126
- **Change:** CHANGE-0018, seventh slice (ADR-0034, What is shown; ADR-0035, Told once, never lost).
  §2.6: which impacts open a digest, how much room they take, which articles are no longer
  stories, and when an impact counts as told; an adapter that cannot show them is refused.
  A bound the ADRs do not set: about 14,000 bytes of impacts in one message, the rest
  leading the next.
- **Affected tasks:** TASK-116

### AMEND-2026-12-27-03

- **Version bump:** 1.124 → 1.125
- **Change:** CHANGE-0018, sixth slice (ADR-0035, How messages reach a destination). §2.5: what a briefing
  says, in which order and words, how hostile text and platform limits are handled.
  api-contracts §3.3: `supports_briefing` and `format_briefing`; §4: the snapshots.
  data-model §1: `Briefing`. Bounds the ADR does not set: the length of a title, a source
  and a link under an impact.
- **Affected tasks:** TASK-115

### AMEND-2026-12-27-02

- **Version bump:** 1.123 → 1.124
- **Change:** api-contracts §5 names the current package version; it is now `0.8.2`, a patch
  release under ADR-0018 with one security fix and no change to a public surface.
- **Affected tasks:** none

### AMEND-2026-12-27-01

- **Version bump:** 1.117 → 1.123
- **Change:** technical-spec §2.1 and §5 say what a run logs about its requests: a
  failed delivery is logged by the kind of error alone, and of `urllib3`'s messages only its
  errors are, since both held the webhook's address. §2.1 also says that `--verbose` can log
  whole prompts. Numbers 1.118 to 1.122 belong to amendments on `develop` that 0.8.2 does
  not include.
- **Affected tasks:** none

### AMEND-2026-12-25-05

- **Version bump:** 1.121 → 1.122
- **Change:** CHANGE-0018, fifth slice (ADR-0034). §2.6: what a run judges, shows the model, records and
  tries again, what it refuses, and what stays out of the log. A bound the ADR does not set:
  an article still not judged after 3 days is set aside, saying so.
- **Affected tasks:** TASK-114

### AMEND-2026-12-25-04

- **Version bump:** 1.120 → 1.121
- **Change:** CHANGE-0018, fourth slice (ADR-0034, Judging the marked articles; Checking the evidence).
  §2.4: `assess_impact`, the levels, the quote check, what an unusable answer means, and one
  event as one impact. api-contracts §3.2: the method.
- **Affected tasks:** TASK-113

### AMEND-2026-12-25-03

- **Version bump:** 1.119 → 1.120
- **Change:** CHANGE-0018, third slice (ADR-0034, Marking). §2.4: with stakes, the scoring prompt lists
  them and each result marks those the article may concern, kept on the article whatever its
  score; without stakes nothing changes. api-contracts §3.2 and data-model §2.1:
  `NewsArticle.stakes`.
- **Affected tasks:** TASK-112

### AMEND-2026-12-25-02

- **Version bump:** 1.118 → 1.119
- **Change:** CHANGE-0018, second slice (ADR-0034, Declaring stakes). §2.2: `stakes`, as a list or a
  file, its bounds, what an error may say, when a stake ends and what `check` lists;
  `impact_max_per_run`. api-contracts §2: both keys.
- **Affected tasks:** TASK-111

### AMEND-2026-12-25-01

- **Version bump:** 1.117 → 1.118
- **Change:** CHANGE-0018, first slice (ADR-0034, ADR-0035, ADR-0036). §4.3: schema version 8
  adds impacts and their articles, the outcome for each marked article, coverage records and
  scored links. api-contracts §3.5: the store's impact and scored-link methods. data-model
  §1, §5 and §6: the tables and their pruning; §1 and §6 still named version 6 as the
  current one and now also describe 7.
- **Affected tasks:** TASK-110

### AMEND-2026-12-18-03

- **Version bump:** 1.116 → 1.117
- **Change:** api-contracts §5 names the current package version; it is now `0.8.1`, a patch
  release under ADR-0018 that changes only the documentation (README, site, diagrams) and
  no public surface.
- **Affected tasks:** none

### AMEND-2026-12-18-02

- **Version bump:** 1.115 → 1.116
- **Change:** api-contracts §5 names the current package version; it is now `0.8.0`, a minor
  release under ADR-0018: the research assistant (CHANGE-0017) adds configuration keys, a
  command, MCP tools and fields, and changes two covered defaults (`kb_ask_max_articles` 20
  → 30; `kb ask` plans by default), each a `**BREAKING:**` entry in `CHANGELOG.md` saying how
  to keep the old behaviour.
- **Affected tasks:** none

### AMEND-2026-12-18-01

- **Version bump:** 1.114 → 1.115
- **Change:** CHANGE-0017 (ADR-0031, ADR-0032, ADR-0033) delivered: a research assistant.
  Audit: §1's overview names kept articles, planning and `kb trends`; §2.1's `kb` group lists
  `kb trends`; §2.4's answer paragraph names `<statements>` and `<areas>` and defers to the
  sections bounds; §2.8's introduction names kept articles, topics and places, and the MCP
  server offers four tools; §4.3 names topics and places among what the knowledge base
  keeps. The change is archived; milestone M12 is met in code and tests.
- **Affected tasks:** TASK-097 … TASK-109

### AMEND-2026-12-17-11

- **Version bump:** 1.113 → 1.114
- **Change:** CHANGE-0017, eleventh slice (ADR-0033, The collections shipped). The
  `health-ai` (16 feeds), `health-regulation` (15) and `veterinary` (15) collections, each
  feed fetched with feedparser's own User-Agent on 2026-12-17. §2.3.
- **Affected tasks:** TASK-106

### AMEND-2026-12-17-10

- **Version bump:** 1.112 → 1.113
- **Change:** CHANGE-0017, tenth slice (ADR-0033, The setting). `feed_collections` reads
  named bundled collections (`default` and `feeds/collections/<name>.json`), merged by
  region in order with each URL once, together with `feed_path` when both are set; `check`
  refuses an empty, unknown or repeated name; the collections ship as package data.
  §2.2, §2.3; api-contracts §2.
- **Affected tasks:** TASK-105

### AMEND-2026-12-17-09

- **Version bump:** 1.111 → 1.112
- **Change:** CHANGE-0017, ninth slice (TASK-108, a fix found while checking the feed
  collections). The RSS source dates an entry by `updated_parsed` when it has no
  `published_parsed`, so `hours_back` applies to Atom feeds dated only by `<updated>` and
  RSS 1.0 feeds dated only by `dc:date`; `published` falls back to the raw `updated`. Entries
  with neither date are kept, as before. §2.3; data-model §2.1.
- **Affected tasks:** TASK-108

### AMEND-2026-12-17-08

- **Version bump:** 1.110 → 1.111
- **Change:** CHANGE-0017, eighth slice (ADR-0032, 4. The answer; 5. What is shown; 7. The
  MCP server). Answers come in at most 6 sections with headings (24 sentences in all) and at
  most 5 suggestions, each citing the call's articles or dropped; asking passes the figures
  and whether and where to suggest in `kb_answer_context`; articles carry topics, places,
  areas and a date. `kb ask` prints headings, labelled suggestions, the figures and sources
  with areas and `read` for kept articles; `--format markdown`. The MCP `ask` returns
  sections, suggestions and figures, and `search` topics, places and areas. §2.4, §2.8;
  api-contracts §1, §3.2.
- **Affected tasks:** TASK-104

### AMEND-2026-12-17-07

- **Version bump:** 1.109 → 1.110
- **Change:** CHANGE-0017, seventh slice (ADR-0032, 2. Selecting; 3. Figures). With a plan,
  selection scores its terms at half weight, puts articles within `since_days` first and
  shares the slots between the areas it names; `kb_ask_max_articles` defaults to 30; the
  figures (count, period, areas, missing areas, top topics) are counted from the selection
  and printed before the sources. §2.2, §2.8, §6; api-contracts §1, §2.
- **Affected tasks:** TASK-103

### AMEND-2026-12-17-06

- **Version bump:** 1.108 → 1.109
- **Change:** CHANGE-0017, sixth slice (ADR-0032, 1. Planning the question). `kb_ask_plan`
  (default `true`); `LLMAdapter.plan_question` and `QuestionPlan`, implemented by the four
  built-in adapters with a forced `plan_search` call on `model_filter`; the plan is
  validated field by field and its terms widen the query; a failure falls back to the
  question's words. `@AC-ask-3` now holds with planning off. §2.2, §2.4, §2.8, §6;
  api-contracts §1, §2, §3.2.
- **Affected tasks:** TASK-102

### AMEND-2026-12-17-05

- **Version bump:** 1.107 → 1.108
- **Change:** CHANGE-0017, fifth slice (ADR-0032, 6. Trends; 7. The MCP server, `trends`).
  `dailyscout kb trends [--since] [--about] [--area] [--limit]` and the MCP `trends` tool
  rank topics and organisations by the rise in the articles naming them between the last
  window and the one before, with no model; search documents carry topics, places and
  areas. §2.8; api-contracts §1.
- **Affected tasks:** TASK-101

### AMEND-2026-12-17-04

- **Version bump:** 1.106 → 1.107
- **Change:** CHANGE-0017, fourth slice (ADR-0031, What is rendered). `topics/<slug>.md` for
  each topic named by at least `kb_min_mentions` articles and `areas/<slug>.md` for each
  area with an article; the index lists both and counts kept articles; a kept article is
  cited as `read`; the manifest's format is 2, and a format-1 manifest is honoured. §2.8.
- **Affected tasks:** TASK-100

### AMEND-2026-12-17-03

- **Version bump:** 1.105 → 1.106
- **Change:** CHANGE-0017, third slice (ADR-0031, Which articles reach the knowledge base).
  `kb_scope`, `"delivered"` (default) or `"kept"`: with `"kept"`, a daily run asks the filter
  for `top_n_stories + collect_max_per_run`, delivers the same digest, and keeps the rest
  with `record_kept` after recording it; a store that cannot keep is refused before
  fetching. `kb build` syncs delivered citations and, with `"kept"`, extracts collected and
  kept articles too. §2.2, §2.6, §2.8; api-contracts §2.
- **Affected tasks:** TASK-098

### AMEND-2026-12-17-02

- **Version bump:** 1.104 → 1.105
- **Change:** CHANGE-0017, second slice (ADR-0031, Topics and places; Areas, by code).
  Extraction asks for at most five topics and five places per article, each with a
  statement, validated as organisations are, and stored as mentions of kind `topic` and
  `place`; an unsummarised article is shown with its snippet. `kb/areas.py` maps places to
  seven world areas by code. §2.4, §2.8; api-contracts §3.2.
- **Affected tasks:** TASK-099

### AMEND-2026-12-17-01

- **Version bump:** 1.103 → 1.104
- **Change:** CHANGE-0017, first slice (ADR-0031, What is stored). Store schema version 7:
  `kb_mentions` accepts topics and places (rebuilt in place), citations keep `region` and
  `delivered`, and collected articles gain `kept_only` for articles kept for the knowledge
  base only. `ArticleStore` gains `record_kept` and `kb_sync_delivered`, and `kb_pending`
  and `kb_pending_count` take a `scope`. §4.3; data-model §1; api-contracts §3.5.
- **Affected tasks:** TASK-097

### AMEND-2026-12-14-01

- **Version bump:** 1.102 → 1.103
- **Change:** api-contracts §5 names the current package version; it is now `0.7.0`, a minor
  release under ADR-0018: research papers as a source (CHANGE-0016) add a source and a
  configuration key, and remove or change nothing covered.
- **Affected tasks:** none

### AMEND-2026-12-12-06

- **Version bump:** 1.101 → 1.102
- **Change:** CHANGE-0016 (ADR-0030) delivered (#505, #507, #509, #511, #513, #515). Audit:
  the architecture diagram (§1.1) names X and research papers among the sources; §1.2's
  HTTP row names the X API and the papers catalogs; §2.3 records that a paper without an
  abstract is scored and summarised from its title, and that with `fetch_article_text` on
  its page is read, so ADR-0030's "never fetches a paper's page" holds for papers with an
  abstract; data-model §2.1 gives papers' `published`, `source`, `region` and `text`. The
  change is archived; milestone M11 is met in code.
- **Affected tasks:** TASK-091 … TASK-096

### AMEND-2026-12-12-05

- **Version bump:** 1.100 → 1.101
- **Change:** CHANGE-0016 (ADR-0030). technical-spec §2.3: at most `papers.max_per_run`
  papers, kept by turns between catalogs, with what was left out logged; Crossref paging
  stops at the bound. Requests are paced per host: Crossref by its stated limit (else one a
  second, or three with `contact_email`), arXiv three seconds apart; a 429 stops that
  catalog and the host waits `Retry-After` (at most 60 s). `contact_email` reaches Crossref
  only.
- **Affected tasks:** TASK-094

### AMEND-2026-12-12-04

- **Version bump:** 1.99 → 1.100
- **Change:** CHANGE-0016 (ADR-0030). technical-spec §2.3: `PapersSource`, registered as
  `papers`, reads the picked disciplines' feeds and Crossref queries; §5 counts papers'
  titles and abstracts as untrusted; §8 names arXiv, HAL and Crossref. api-contracts §2
  names the source. ADR-0030's version rule is applied as the live records require: OSF's
  servers register a version-less DOI with every version, so a paper counts as new only
  when its first version is in the window (or its server versions nothing), and only
  Crossref `subtype: preprint` records are papers.
- **Affected tasks:** TASK-093

### AMEND-2026-12-12-03

- **Version bump:** 1.98 → 1.99
- **Change:** CHANGE-0016 (ADR-0030). technical-spec §2.2 and api-contracts §2: `papers`,
  validated field by field; an unknown discipline is named with the valid ids; with
  `papers` among the sources, at least one discipline is needed. No environment variable.
- **Affected tasks:** TASK-092

### AMEND-2026-12-12-02

- **Version bump:** 1.97 → 1.98
- **Change:** CHANGE-0016 (ADR-0030). technical-spec §2.3: the package ships
  `feeds/papers.json`, eighteen disciplines each with a name and its feeds or Crossref
  queries, loaded and checked by `sources/papers_catalog.py`. Every feed and query was read
  against the live catalog on 2026-12-12. Nothing reads the catalog yet.
- **Affected tasks:** TASK-091

### AMEND-2026-12-12-01

- **Version bump:** 1.96 → 1.97
- **Change:** api-contracts §5 names the current package version; it is now `0.6.2`, a patch release
  under ADR-0018: the digest heading and Slack footer wording (CHANGE-0015) are outside
  the covered surfaces.
- **Affected tasks:** none

### AMEND-2026-12-11-02

- **Version bump:** 1.95 → 1.96
- **Change:** Folds CHANGE-0015 as delivered (#492). §2.5: the daily heading is `schedule.daily_title`,
  *Daily Scout digest — 10 December 2026*, and the Slack footer reads *Reported by Daily
  Scout • …*. §2.6: `period_title` reads *Daily Scout weekly digest — …* or *Daily Scout
  monthly digest — …*.
- **Affected tasks:** TASK-089, TASK-090

### AMEND-2026-12-11-01

- **Version bump:** 1.94 → 1.95
- **Change:** api-contracts §5 names the current package version; it is now `0.6.1`, a patch release
  under ADR-0018: no covered surface changes. It ships the Docker image changes (unprivileged
  user, `/data` volume, lock-based build), workflow hardening and Python 3.15.
- **Affected tasks:** none

### AMEND-2026-12-10-07

- **Version bump:** 1.93 → 1.94
- **Change:** §6 (security): the known weakness "the Docker image runs as root" is resolved. The image runs as uid 10001 and sets `XDG_DATA_HOME=/data`, a declared volume, so the default store survives between runs when a volume is mounted; the guides mount one. A fix (#482), so no CHANGE.
- **Affected tasks:** none

### AMEND-2026-12-10-06

- **Version bump:** 1.92 → 1.93
- **Change:** §1.2: Python 3.15 joins the CI matrix and the package classifiers. Its last blocker, `rpds-py` without a 3.15 wheel, is lifted by 2026.9.1. A fix (480), so no CHANGE.
- **Affected tasks:** none

### AMEND-2026-12-10-05

- **Version bump:** 1.91 → 1.92
- **Change:** §6 (security): the Docker image's runtime dependencies come from `uv.lock`, each checked against its hash, instead of being resolved at build time; the base and `uv` images are pinned by digest, and the PR `build` check fails on any package not at its locked version. A fix (#478), so no CHANGE.
- **Affected tasks:** none

### AMEND-2026-12-10-04

- **Version bump:** 1.90 → 1.91
- **Change:** api-contracts §5 names the current package version; it is now `0.6.0`, a minor release
  under ADR-0018 (a new command, `prices suggest`, and security fixes).
- **Affected tasks:** none

### AMEND-2026-12-10-03

- **Version bump:** 1.89 → 1.90
- **Change:** §1.2: the `requests` floor rises from 2.31 to 2.33 and the `litellm` extra gains a floor of 1.95 (from 1.35): every earlier release of either has a published advisory. The lock also moves 14 transitive packages past theirs. A fix (#458), so no CHANGE.
- **Affected tasks:** none

### AMEND-2026-12-10-02

- **Version bump:** 1.88 → 1.89
- **Change:** §7: `LiteLLMAdapter` holds LiteLLM's loggers at WARNING unless `LITELLM_LOG` is set. LiteLLM 1.113 routes its INFO records to stdout, the stream `run --dry-run` and `report` print to; earlier releases already put a blank `INFO` line per call in the run log. A fix (#454), so no CHANGE.
- **Affected tasks:** none

### AMEND-2026-12-10-01

- **Version bump:** 1.87 → 1.88
- **Change:** technical-spec §2.1: `discover`'s YouTube hint applies to `youtube.com` and its
  subdomains only; a lookalike host such as `notyoutube.com` no longer matched by suffix.
  §9 records the fix.
- **Affected tasks:** none

### AMEND-2026-12-09-05

- **Version bump:** 1.86 → 1.87
- **Change:** technical-spec §1.2: the CI matrix tests Python 3.11, 3.12, 3.13 and 3.14, and
  pyproject declares 3.13 and 3.14. Python 3.15 is not yet installable: locked
  dependencies (`pydantic-core`, `tiktoken`) publish no 3.15 wheels.
- **Affected tasks:** none

### AMEND-2026-12-09-04

- **Version bump:** 1.85 → 1.86
- **Change:** CHANGE-0014 (ADR-0029) delivered. Audit: technical-spec §2.2 no longer says no price
  is fetched, only that no run fetches one; §1.2 names the price list's timeout; §5 treats
  the list as third-party data. The change is archived; milestone M10 is met in code.
- **Affected tasks:** TASK-085 … TASK-088

### AMEND-2026-12-09-03

- **Version bump:** 1.84 → 1.85
- **Change:** CHANGE-0014 (ADR-0029), second slice. technical-spec §2.1 has nine commands, two of
  them groups, and documents `prices suggest`; api-contracts §1 adds its contract.
- **Affected tasks:** TASK-086

### AMEND-2026-12-09-02

- **Version bump:** 1.83 → 1.84
- **Change:** CHANGE-0014 (ADR-0029), first slice. technical-spec §6 states that runs read no price
  but `prices`, and how `price_list.py` reads the list and matches each configured model
  to its provider's entry; §8 names the list.
- **Affected tasks:** TASK-085

### AMEND-2026-12-09-01

- **Version bump:** 1.82 → 1.83
- **Change:** api-contracts §5 names the current package version; it is now `0.5.1`, a
  patch release under ADR-0018 (a CI fix and the new description and logo).
- **Affected tasks:** none

### AMEND-2026-12-08-01

- **Version bump:** 1.81 → 1.82
- **Change:** a resolved-defects row records that the source archive now lists what it
  ships, since hatch's default packed locally excluded files from a local build.
- **Affected tasks:** none

### AMEND-2026-12-06-01

- **Version bump:** 1.80 → 1.81
- **Change:** api-contracts §5 said `dailyscout.__version__` was still `0.4.0` and not yet
  bumped. It is now `0.5.0`, the first release under ADR-0018's rule.
- **Affected tasks:** none

### AMEND-2026-12-04-19

- **Version bump:** 1.79 → 1.80
- **Change:** CHANGE-0013 (ADR-0028) delivered. Audit: technical-spec §1 names X and the
  new feed kinds among the sources; §6 bounds the X source's requests; data-model §2.1's
  `published`, `source` and `region` describe X articles. The change is archived; milestone
  M9 is met in code.
- **Affected tasks:** TASK-079 … TASK-084

### AMEND-2026-12-04-18

- **Version bump:** 1.78 → 1.79
- **Change:** CHANGE-0013 (ADR-0028). technical-spec §2.1 and api-contracts §1: an X
  profile address is looked up once with the token and printed as an `x.accounts` entry,
  with a note that it was one paid read.
- **Affected tasks:** TASK-082

### AMEND-2026-12-04-17

- **Version bump:** 1.77 → 1.78
- **Change:** CHANGE-0013 (ADR-0028). technical-spec §2.3, §5, §7, §8 and api-contracts
  §2, §3.1: `XSource`, registered as `x`, over API v2 with `X_BEARER_TOKEN`, bounded per
  run and by budget, ending only X's part on failure.
- **Affected tasks:** TASK-081

### AMEND-2026-12-04-16

- **Version bump:** 1.76 → 1.77
- **Change:** CHANGE-0013 (ADR-0028). technical-spec §2.1, §2.6 and §4.3; api-contracts
  §3.1 and §3.5; data-model: `SourceAdapter.usage`, `set_budget` and `parts`; budgets
  from the ledger before fetching; source units logged, costed and kept after; schema
  version 6 adds the ledger's `kind` and `unit`; `cost` lists sources.
- **Affected tasks:** TASK-080

### AMEND-2026-12-04-15

- **Version bump:** 1.75 → 1.76
- **Change:** CHANGE-0013 (ADR-0028). technical-spec §2.2 and api-contracts §2: `x`,
  validated field by field; `prices.sources`; a budget needs a post price; `check` lists
  `X_BEARER_TOKEN` when `x` is a source.
- **Affected tasks:** TASK-079

### AMEND-2026-12-04-14

- **Version bump:** 1.74 → 1.75
- **Change:** CHANGE-0012 (ADR-0027) delivered. Audit: the architecture diagram (§1.1) gains
  the Substack and video steps; §8 lists the new integrations; §5 counts feed content and
  video accounts as untrusted; data-model §2.2's lifecycle gains both steps. The change is
  archived; milestone M8 is met in code.
- **Affected tasks:** TASK-069 … TASK-078

### AMEND-2026-12-04-13

- **Version bump:** 1.73 → 1.74
- **Change:** CHANGE-0012 (ADR-0027). technical-spec §2.1 (eight commands) and
  api-contracts §1 add `discover URL`.
- **Affected tasks:** TASK-076

### AMEND-2026-12-04-12

- **Version bump:** 1.72 → 1.73
- **Change:** CHANGE-0012 (ADR-0027). technical-spec §2.2 and §2.4: with analysis on, the
  best-scored videos up to the bound are described by the Gemini adapter after scoring and
  summarised from the account; failures keep the description.
- **Affected tasks:** TASK-075

### AMEND-2026-12-04-11

- **Version bump:** 1.71 → 1.72
- **Change:** CHANGE-0012 (ADR-0027). technical-spec §2.4 and api-contracts §3.2:
  `LLMAdapter.describe_video`, non-abstract, implemented by Gemini at low media resolution
  with the video framed as untrusted.
- **Affected tasks:** TASK-074

### AMEND-2026-12-04-10

- **Version bump:** 1.70 → 1.71
- **Change:** CHANGE-0012 (ADR-0027). technical-spec §2.2 and api-contracts §2: the three
  YouTube keys; analysis without a model is a problem; with analysis on, `GOOGLE_API_KEY`
  and the `gemini` extra are required.
- **Affected tasks:** TASK-073

### AMEND-2026-12-04-09

- **Version bump:** 1.69 → 1.70
- **Change:** CHANGE-0012 (ADR-0027). technical-spec §2.4, §5 and §7: `SUBSTACK_SID`,
  read after scoring for `*.substack.com` posts, the cookie checked against every hop.
- **Affected tasks:** TASK-072

### AMEND-2026-12-04-08

- **Version bump:** 1.68 → 1.69
- **Change:** CHANGE-0012 (ADR-0027). technical-spec §2.1 and §2.7 and api-contracts §1:
  `report --with-text` shows each article's stored text, quoted and escaped.
- **Affected tasks:** TASK-071

### AMEND-2026-12-04-07

- **Version bump:** 1.67 → 1.68
- **Change:** CHANGE-0012 (ADR-0027). technical-spec §2.2, §2.4, §4.3; api-contracts §2;
  data-model §1, §2.1, §5, §6; PRD US-006 (1.6): delivered and collected articles keep
  their text (schema version 5, a column migration); `retention_days` defaults to 365.
  ADR-0017's "never stored" is superseded.
- **Affected tasks:** TASK-070

### AMEND-2026-12-04-06

- **Version bump:** 1.66 → 1.67
- **Change:** CHANGE-0012 (ADR-0027). technical-spec §2.3 and §2.4 and data-model §2.1:
  the RSS source keeps an entry's own content as `text`, capped; page fetching skips
  articles that have it.
- **Affected tasks:** TASK-069

### AMEND-2026-12-04-05

- **Version bump:** 1.65 → 1.66
- **Change:** CHANGE-0011 (ADR-0026) delivered. Audit: technical-spec §2.2 now names every
  reader of `prices`; PRD NFR-008 (1.5) records that cost is stated from the reader's
  prices, its target still open. The change is archived; milestone M7 is met in code.
- **Affected tasks:** TASK-063 … TASK-068

### AMEND-2026-12-04-04

- **Version bump:** 1.64 → 1.65
- **Change:** CHANGE-0011 (ADR-0026). technical-spec §2.1 and api-contracts §1 add `cost`,
  the seventh command: a window's cost from the ledger at today's prices, per model and
  per command, with a daily average and a 30-day projection.
- **Affected tasks:** TASK-066

### AMEND-2026-12-04-03

- **Version bump:** 1.63 → 1.64
- **Change:** CHANGE-0011 (ADR-0026). technical-spec §2.8 and §4.3, api-contracts §3.5 and
  data-model §1, §2.3, §5, §6: schema version 4 adds `usage_ledger`; `run`, `kb build` and
  `kb ask` keep their usage in it, `kb serve` none; `kb ask` now writes only the ledger.
- **Affected tasks:** TASK-065

### AMEND-2026-12-04-02

- **Version bump:** 1.62 → 1.63
- **Change:** CHANGE-0011 (ADR-0026). technical-spec §6: `run`, `kb build` and `kb ask`
  log a cost per model and a total from `prices`, naming unpriced models; the sentence
  "Tokens are not converted to money" is replaced.
- **Affected tasks:** TASK-064

### AMEND-2026-12-04-01

- **Version bump:** 1.61 → 1.62
- **Change:** CHANGE-0011 (ADR-0026). technical-spec §2.1 and §2.2 and api-contracts §2:
  `prices` with `currency` and `models`, validated field by field; `check` reports the
  priced models and warns about unpriced configured ones.
- **Affected tasks:** TASK-063

### AMEND-2026-12-03-08

- **Version bump:** 1.60 → 1.61
- **Change:** CHANGE-0010 (ADR-0025) delivered. Audit of the spec against the code:
  technical-spec §1 now says a weekly or monthly run collects and posts only when due;
  §4.3 and data-model §5 say pruning also follows every scheduled run; data-model §2.2's
  lifecycle gains the scheduled path. The change is archived.
- **Affected tasks:** TASK-054 … TASK-062

### AMEND-2026-12-03-07

- **Version bump:** 1.59 → 1.60
- **Change:** CHANGE-0010 (ADR-0025). technical-spec §2.7 and api-contracts §1: `report`
  lists collected but undelivered articles, marked and counted apart.
- **Affected tasks:** TASK-060

### AMEND-2026-12-03-06

- **Version bump:** 1.58 → 1.59
- **Change:** CHANGE-0010 (ADR-0025). technical-spec §2.1 and api-contracts §1: `check`
  prints the schedule and the next delivery for a weekly or monthly schedule, reading the
  last delivery read-only.
- **Affected tasks:** TASK-059

### AMEND-2026-12-03-05

- **Version bump:** 1.57 → 1.58
- **Change:** CHANGE-0010 (ADR-0025). technical-spec §2.6: a weekly or monthly `run`
  collects, then delivers the period when due; §2.2 and §4.3 now name `run` as the reader of
  the settings and tables; `period_title` is added to `schedule.py`.
- **Affected tasks:** TASK-058

### AMEND-2026-12-03-04

- **Version bump:** 1.56 → 1.57
- **Change:** CHANGE-0010 (ADR-0025). technical-spec §2.5 and api-contracts §3.3:
  `DeliveryAdapter.format_period_message(articles, title)`, non-abstract; the four built-ins
  put the title where the daily heading goes.
- **Affected tasks:** TASK-057

### AMEND-2026-12-03-03

- **Version bump:** 1.55 → 1.56
- **Change:** CHANGE-0010 (ADR-0025). technical-spec §4.3, api-contracts §3.5 and
  data-model §1, §5 and §6: schema version 3 adds `collected_articles` and `deliveries`,
  migrated in place with the log filled from existing runs; seven non-abstract collection
  methods on `ArticleStore`.
- **Affected tasks:** TASK-056

### AMEND-2026-12-03-02

- **Version bump:** 1.54 → 1.55
- **Change:** CHANGE-0010 (ADR-0025). technical-spec §2.6 gains `schedule.py`: boundaries
  at 00:00 UTC and when a delivery is due.
- **Affected tasks:** TASK-055

### AMEND-2026-12-03-01

- **Version bump:** 1.53 → 1.54
- **Change:** CHANGE-0010 (ADR-0025). technical-spec §2.2 and api-contracts §2 gain
  `delivery_schedule`, `delivery_weekday`, `delivery_day` and `collect_max_per_run`; the
  schema now rejects a value outside a key's fixed set of names.
- **Affected tasks:** TASK-054

### AMEND-2026-12-01-08

- **Version bump:** 1.52 → 1.53
- **Changed sections:** technical-spec §1, §6, §7, §8
- **Reason:** CHANGE-0009 delivered (ADR-0024). Its slices were folded with the code
  (AMEND-2026-12-01-01 … -07); this is the delivery audit. It completes milestone M6 in code.
- **Previous text:** §1 said there was no server; §6 knew nothing of asking's cost; §7 listed
  `DAILYSCOUT_CONFIG` for four commands; §8 said nothing of how an MCP client connects.
- **New text:** §1 names `kb ask` and `kb serve` as the one long-running, stdio-only,
  write-free process; §6 bounds a question to one call of `kb_ask_max_articles` articles;
  §7 lists every `kb` subcommand; §8 says an MCP client connects over stdio, never the
  network.
- **Affected backlog tasks:** TASK-045 … TASK-053
- **ADR impact:** completes ADR-0024's Compliance items.
- **Risk:** LOW — documentation only.

### AMEND-2026-12-01-07

- **Version bump:** 1.51 → 1.52
- **Change:** CHANGE-0009 (ADR-0024). technical-spec §2.1 lists `kb serve`; §2.8 gains the
  server (the missing-extra exit, stdio only, the three tools, read-only by construction);
  §5 covers it. api-contracts §1 gains `dailyscout kb serve` and its tools as a public
  contract, and §5 adds the tools to what SemVer covers.
- **Affected tasks:** TASK-051

### AMEND-2026-12-01-06

- **Version bump:** 1.50 → 1.51
- **Change:** CHANGE-0009 (ADR-0024). technical-spec §1.2 lists the `mcp` extra (`mcp>=2.3,<3`),
  imported only by `dailyscout kb serve`. The core dependencies are unchanged.
- **Affected tasks:** TASK-050

### AMEND-2026-12-01-05

- **Version bump:** 1.49 → 1.50
- **Change:** CHANGE-0009 (ADR-0024). technical-spec §2.1 lists `kb ask`; §2.8 gains the
  command: no knowledge base, nothing selected, the one call, the printed answer, exit codes;
  §5 covers the framed question and the control-character stripping. api-contracts §1 gains
  `dailyscout kb ask`.
- **Affected tasks:** TASK-049

### AMEND-2026-12-01-04

- **Version bump:** 1.48 → 1.49
- **Change:** CHANGE-0009 (ADR-0024). technical-spec §2.4 gains `answer_question`: one
  forced call on `model_summarize`, the framed question and articles, and the validation
  (citations from the call only, uncited sentences dropped, at most 12 sentences of at most
  400 characters, questions at most 500). api-contracts §3.2 gains the method, `KBAnswer`
  and `AnswerSentence`; §3.2's index row is added.
- **Affected tasks:** TASK-048

### AMEND-2026-12-01-03

- **Version bump:** 1.47 → 1.48
- **Change:** CHANGE-0009 (ADR-0024). technical-spec §2.8 gains *Asking* and its
  selection: one document per citation, named organisations first, BM25 for the rest,
  deterministic ties, the `kb_ask_max_articles` bound, and nothing selected without a
  shared token.
- **Affected tasks:** TASK-047

### AMEND-2026-12-01-02

- **Version bump:** 1.46 → 1.47
- **Change:** CHANGE-0009 (ADR-0024). api-contracts §3.5 gains the non-abstract
  `kb_article_texts(links)`, returning an empty dict by default; data-model §2 states that
  asking reads summaries and reasons through it and writes nothing. The schema is unchanged.
- **Affected tasks:** TASK-046

### AMEND-2026-12-01-01

- **Version bump:** 1.45 → 1.46
- **Change:** CHANGE-0009 (ADR-0024). technical-spec §2.2 and api-contracts §2 gain
  `kb_ask_max_articles`, an integer ≥ 1, default 20.
- **Affected tasks:** TASK-045

### AMEND-2026-11-30-06

- **Version bump:** 1.44 → 1.45
- **Changed sections:** technical-spec §1, §5, §6, §7; api-contracts §1; data-model §2.2;
  PRD NFR-009
- **Reason:** CHANGE-0008 delivered (ADR-0023). Its slices were folded with the code
  (AMEND-2026-11-30-01 … -05); this is the delivery audit. It completes milestone M5 in code.
- **Previous text:** §1 described one invocation; §5 and §6 knew nothing of the build; §7
  and api-contracts §1 listed config resolution for three commands; the lifecycle ended at
  delivery; NFR-009 had no exception.
- **New text:** each names `kb build`; §5 records the knowledge base's untrusted text and
  its boundaries; §6 its cost bounds; NFR-009 the `kb_*` exception ADR-0023 accepted.
- **Affected backlog tasks:** TASK-038 … TASK-044
- **ADR impact:** completes ADR-0023's Compliance items.
- **Risk:** LOW — documentation only.

### AMEND-2026-11-30-05

- **Version bump:** 1.43 → 1.44
- **Changed sections:** technical-spec §2.1, §2.8; api-contracts §1
- **Reason:** CHANGE-0008, TASK-042 — the command that extracts, renders and writes
  (ADR-0023 The operation, Ownership).
- **Previous text:** five commands; §2.8 described rendering only.
- **New text:** six commands, `kb` a group with `kb build`; the build's steps, the manifest
  and ownership rule, and its exit codes.
- **Affected backlog tasks:** TASK-042
- **ADR impact:** implements ADR-0023 (The operation, Ownership).
- **Risk:** MEDIUM — the first command that writes files outside the store; it refuses to
  overwrite any it did not write.

### AMEND-2026-11-30-04

- **Version bump:** 1.42 → 1.43
- **Changed sections:** technical-spec §2.8 (new), §3.2; api-contracts §3.5
- **Reason:** CHANGE-0008, TASK-041 — pages rendered from stored extractions with no model
  and no clock (ADR-0023 What is rendered). §3.2's interface index also gains
  `extract_mentions` and the `kb_*` store methods, which AMEND-2026-11-30-02 and -03 left
  out of it.
- **Previous text:** no knowledge-base section; `KBCitation` carried no build id.
- **New text:** §2.8 — the files, page thresholds, citations, escaping, paths, the change
  log and determinism; snapshot citations carry the build that sent them.
- **Affected backlog tasks:** TASK-041
- **ADR impact:** implements ADR-0023 (What is rendered).
- **Risk:** LOW — pure function; nothing writes its output until `kb build` (TASK-042).

### AMEND-2026-11-30-03

- **Version bump:** 1.41 → 1.42
- **Changed sections:** technical-spec §2.4; api-contracts §3.2
- **Reason:** CHANGE-0008, TASK-040 — the one model operation the knowledge base needs
  (ADR-0023 What the model is asked), under ADR-0019's boundaries.
- **Previous text:** `LLMAdapter` had two operations.
- **New text:** a non-abstract `extract_mentions`, its prompt, tool and answer validation,
  and that a failed batch leaves its articles for a later build.
- **Affected backlog tasks:** TASK-040
- **ADR impact:** implements ADR-0023 (What the model is asked); applies ADR-0019 and
  ADR-0020.
- **Risk:** LOW — additive; nothing calls it until `kb build` (TASK-042).

### AMEND-2026-11-30-02

- **Version bump:** 1.40 → 1.41
- **Changed sections:** technical-spec §4.3; data-model §1, §5, §6; api-contracts §3.5
- **Reason:** CHANGE-0008, TASK-039 — the store holds extractions and citations that
  outlive pruning (ADR-0023 What is stored).
- **Previous text:** schema version 1; a file of any other version refused; no migration
  path.
- **New text:** schema version 2 with `kb_builds`, `kb_citations`, `kb_extracted` and
  `kb_mentions`; a version-1 file migrated in place; the `kb_*` tables exempt from pruning;
  four non-abstract `ArticleStore` methods.
- **Affected backlog tasks:** TASK-039
- **ADR impact:** implements ADR-0023 (What is stored).
- **Risk:** MEDIUM — the first schema migration; additive, tested from a version-1 file.

### AMEND-2026-11-30-01

- **Version bump:** 1.39 → 1.40
- **Changed sections:** technical-spec §2.2; api-contracts §2
- **Reason:** CHANGE-0008, TASK-038 — `kb_path`, `kb_min_mentions` and
  `kb_max_articles_per_build` (ADR-0023 Configuration), validated by `check` before anything
  is built.
- **Previous text:** no knowledge-base keys.
- **New text:** the two counts in `_DEFAULT_CONFIG` (3 and 300) and all three keys in the
  contract table; `kb_path` resolves beside the store file when unset.
- **Affected backlog tasks:** TASK-038
- **ADR impact:** implements ADR-0023 (Configuration).
- **Risk:** LOW — additive keys; nothing reads them yet.

### AMEND-2026-11-29-08

- **Version bump:** 1.38 → 1.39
- **Changed sections:** data-model §4
- **Reason:** #266 — §4's ADR candidate, settled by ADR-0022; its "enforced nowhere at
  runtime" was also stale since ADR-0019's validation.
- **Previous text:** `category` not an enum in code, the constraint enforced nowhere, and an
  open choice between an enum and the string contract.
- **New text:** the string contract, the three meaningful values, and the runtime check
  that does exist.
- **Affected backlog tasks:** none
- **ADR impact:** implements ADR-0022.
- **Risk:** LOW — documentation only; behaviour is unchanged.

### AMEND-2026-11-29-07

- **Version bump:** 1.37 → 1.38
- **Changed sections:** brief Success Outcomes
- **Reason:** #264 — AMEND-2026-11-29-06 resolved brief Q1 but left outcome 3 and the note
  beneath it saying no measurement method was agreed.
- **Previous text:** outcome 3 `[OPEN - REQUIRES INPUT]`; "no target numbers or dates are set".
- **New text:** outcome 3's signal is ADR-0021's evaluation; no dates are set by design.
- **Affected backlog tasks:** none
- **ADR impact:** none.
- **Risk:** LOW — documentation only.

### AMEND-2026-11-29-06

- **Version bump:** 1.36 → 1.37
- **Changed sections:** PRD §1 Objective 3, US-004 (PRD 1.3); brief Open Questions;
  milestones M3
- **Reason:** #261. The owner chose an opt-in evaluation harness; ADR-0021 decides it.
- **Previous text:** Objective 3's target and method, and US-004's last criterion, were
  `[OPEN - REQUIRES INPUT]`.
- **New text:** precision@5 with each of two contrasting profiles against no profile, over
  `evals/relevance/`; target: higher than the baseline for every profile.
- **Affected backlog tasks:** none
- **ADR impact:** implements ADR-0021.
- **Risk:** LOW — a development tool and documentation; nothing in the package changes.

### AMEND-2026-11-29-05

- **Version bump:** 1.35 → 1.36
- **Changed sections:** technical-spec §6; api-contracts §3.2; PRD NFR-008 (PRD 1.2)
- **Reason:** #258, the owner's "measure first" for NFR-008. Nothing recorded tokens, so a
  run's cost could not be known.
- **Previous text:** §6, "no performance target has ever been specified or measured".
- **New text:** what each run logs, where the counts come from, and that the target is set
  from those measurements.
- **Affected backlog tasks:** none
- **ADR impact:** implements ADR-0020.
- **Risk:** LOW — additive: new log lines and a non-abstract method.

### AMEND-2026-11-29-04

- **Version bump:** 1.34 → 1.35
- **Changed sections:** technical-spec §2.4, §5
- **Reason:** ADR-0019, decision 1. With #251 and #252 already folded, this completes the
  ADR and settles §5's ADR candidate.
- **Previous text:** articles were pasted into prompts as `Article N:` / `Title:` lines; §5
  said no prompt-injection mitigation exists.
- **New text:** escaped `<article number="N">` elements, a fixed data notice on every system
  prompt, and §5's account of the mitigations and the residual risk.
- **Affected backlog tasks:** none
- **ADR impact:** completes ADR-0019.
- **Risk:** LOW — prompts change, so scores may shift slightly for the same articles.

### AMEND-2026-11-29-03

- **Version bump:** 1.33 → 1.34
- **Changed sections:** technical-spec §2.5, §2.7; api-contracts §4; PRD US-009 (PRD 1.1)
- **Reason:** #252 — Slack, Teams, Google Chat and the period report rendered titles and
  summaries as markup, contrary to NFR-003; a feed title could notify a Slack channel.
- **Previous text:** only the email HTML part escaped; Teams used a Markdown `[title](link)`;
  every adapter emitted every link, whatever its scheme.
- **New text:** per-platform escaping; Teams articles as `TextRun`s; only `http(s)` links are
  made clickable, everywhere.
- **Affected backlog tasks:** none
- **ADR impact:** implements ADR-0019, decisions 3 and 4.
- **Risk:** MEDIUM — the Teams payload changes shape (`RichTextBlock`, schema 1.2+, within
  the card's declared 1.4).

### AMEND-2026-11-29-02

- **Version bump:** 1.32 → 1.33
- **Changed sections:** technical-spec §2.4
- **Reason:** #251 — `article_number` 0 wrote onto the last article of a batch, a repeated
  number delivered an article twice, and scores were never range-checked. ADR-0019 decides
  the validation.
- **Previous text:** answers were applied as returned.
- **New text:** the validation rules, and that a bad entry costs one article, not its batch.
- **Affected backlog tasks:** none
- **ADR impact:** implements ADR-0019, decision 2.
- **Risk:** LOW — a well-formed answer applies exactly as before.

### AMEND-2026-11-29-01

- **Version bump:** 1.31 → 1.32
- **Changed sections:** api-contracts §5
- **Reason:** ADR-0018 settles §5's open question on interface guarantees (#248).
- **Previous text:** no interface is versioned or guaranteed; whether they become so was open.
- **New text:** from 0.5.0 the three surfaces follow SemVer's 0.x convention, full guarantees
  from 1.0; what is and is not covered.
- **Affected backlog tasks:** none
- **ADR impact:** implements ADR-0018.
- **Risk:** LOW — documentation; the promise binds future releases.

### AMEND-2026-11-28-11

- **Version bump:** 1.30 → 1.31
- **Changed sections:** technical-spec §1.1; data-model §2.2
- **Reason:** CHANGE-0007 delivered (ADR-0017). Its slices were folded with the code
  (AMEND-2026-11-28-09, -10); this is the delivery audit. It completes milestone M4.
- **Previous text:** the flow and the lifecycle went straight from filtering to summarising.
- **New text:** both show the optional article-text step between them.
- **Affected backlog tasks:** TASK-033 … TASK-037
- **ADR impact:** none.
- **Risk:** LOW — documentation only.

### AMEND-2026-11-28-10

- **Version bump:** 1.29 → 1.30
- **Changed sections:** technical-spec §2.4, §5, §6; data-model (`NewsArticle.text`)
- **Reason:** CHANGE-0007 (ADR-0017), second slice. TASK-034's fetcher and TASK-035's step
  give the summarising prompt the article's own text when `fetch_article_text` is on.
- **Previous text:** "Summaries can therefore only restate the feed's teaser. Fetching full
  article text would lift that … it would arrive as a `CHANGE-NNNN`, not a fix."
- **New text:** scoring stays on the description; with article text on, the survivors' pages
  are read politely after filtering and the summarising prompt includes their text.
- **Affected backlog tasks:** TASK-034, TASK-035
- **ADR impact:** none — implements ADR-0017.
- **Risk:** LOW — off by default; every fetch failure falls back to the description.

### AMEND-2026-11-28-09

- **Version bump:** 1.28 → 1.29
- **Changed sections:** technical-spec §1.2, §2.1 (`check`), §2.2; api-contracts §2
- **Reason:** CHANGE-0007 (ADR-0017), folded task by task. TASK-033 adds the two settings and
  the optional `fulltext` extra, whose absence is reported before any work.
- **Previous text:** no article-text keys or extra.
- **New text:** `fetch_article_text` (default false) and `article_text_max_chars` (default
  4000); a missing extra fails `check` and `run` up front when the feature is on.
- **Affected backlog tasks:** TASK-033
- **ADR impact:** none — implements ADR-0017.
- **Risk:** LOW — off by default; nothing fetches article text yet.

### AMEND-2026-11-28-08

- **Version bump:** 1.27 → 1.28
- **Changed sections:** technical-spec §2.3, §6, §8
- **Reason:** a defect fix (#229). 7 of the 25 bundled feeds failed on every run (403, 404 or
  429). Two moved (Tech in Asia, VentureBeat, now via their FeedBurner feeds); four outlets
  closed or withdrew their feeds and were replaced within their region (KrASIA → SCMP Tech,
  ArcticStartup → UKTN, Protocol → GeekWire, Axios Tech → WIRED Business); Indie Hackers
  has no feed any more and was dropped.
- **Previous text:** "`US/NORAM` (11) = 25 feeds"; "the 25 bundled feeds can take at most
  12.5 minutes"; "25 public RSS feeds".
- **New text:** `US/NORAM` (10) = 24 feeds; at most 12 minutes; 24 public RSS feeds.
- **Affected backlog tasks:** none
- **ADR impact:** none.
- **Risk:** LOW — feed content only; digests from default installs draw on 24 working feeds
  instead of 18.

### AMEND-2026-11-28-07

- **Version bump:** 1.26 → 1.27
- **Changed sections:** technical-spec §1.1, §6; data-model §2.2, §3
- **Reason:** CHANGE-0006 delivered (ADR-0015). Its two slices were folded with the code
  (AMEND-2026-11-28-05, -06); this is the delivery audit.
- **Previous text:** the flow and the data-model lifecycle named `RSSSource.fetch()` alone;
  the dedup invariant spoke of one source.
- **New text:** a source list is merged before scoring, deduplicated across sources with the
  first-listed winning; its fetch bounds add up (§6).
- **Affected backlog tasks:** TASK-029 … TASK-032
- **ADR impact:** none.
- **Risk:** LOW — documentation only.

### AMEND-2026-11-28-06

- **Version bump:** 1.25 → 1.26
- **Changed sections:** technical-spec §1, §2.3; api-contracts §3.4
- **Reason:** CHANGE-0006 (ADR-0015), second slice. TASK-030 combines the listed sources.
- **Previous text:** "One invocation fetches articles from one source"; "one source serves
  a run".
- **New text:** a list is served by `CombinedSource`: list order, first-listed wins on the
  same link or title, a raising source isolated and logged, one scoring pool.
- **Affected backlog tasks:** TASK-030
- **ADR impact:** none — implements ADR-0015.
- **Risk:** LOW — the string form returns the single adapter as before.

### AMEND-2026-11-28-05

- **Version bump:** 1.24 → 1.25
- **Changed sections:** technical-spec §2.1 (`check`), §2.2; api-contracts §1, §2
- **Reason:** CHANGE-0006 (ADR-0015), folded task by task. TASK-029 lets `source` be a list.
- **Previous text:** `source` — string.
- **New text:** `source` — a string, or a non-empty list of distinct names, each reported by
  index when malformed or unknown.
- **Affected backlog tasks:** TASK-029
- **ADR impact:** none — implements ADR-0015.
- **Risk:** LOW — the string form is unchanged; a list validates but is not yet combined.

### AMEND-2026-11-28-04

- **Version bump:** 1.23 → 1.24
- **Changed sections:** technical-spec §1, §1.1, §1.2, §2.4, §5, §6
- **Reason:** CHANGE-0005 delivered (ADR-0014). Its two slices were folded with the code
  (AMEND-2026-11-28-02, -03); this is the delivery audit for claims that still assumed RSS
  was the only source.
- **Previous text:** "One invocation fetches RSS articles"; the flow diagram's
  `RSSSource.fetch()`; "Feed content is untrusted input".
- **New text:** one source per run, RSS or Hacker News; source content is untrusted; the
  Hacker News request is bounded in §6.
- **Affected backlog tasks:** TASK-025 … TASK-028
- **ADR impact:** none.
- **Risk:** LOW — documentation only.

### AMEND-2026-11-28-03

- **Version bump:** 1.22 → 1.23
- **Changed sections:** technical-spec §2.3, §8; data-model §2 (article fields); api-contracts §2
- **Reason:** CHANGE-0005 (ADR-0014), second slice. TASK-026 ships the `hackernews` adapter.
- **Previous text:** "`RSSSource` is the only source implementation shipped".
- **New text:** two sources ship; §2.3 gains a Hacker News subsection (request, ordering,
  mapping, bounds, failure).
- **Affected backlog tasks:** TASK-026
- **ADR impact:** none — implements ADR-0014.
- **Risk:** LOW — a new source selected only by name; RSS is unchanged.

### AMEND-2026-11-28-02

- **Version bump:** 1.21 → 1.22
- **Changed sections:** technical-spec §2.2; api-contracts §2
- **Reason:** CHANGE-0005 (ADR-0014), folded task by task. TASK-025 adds the two Hacker News
  settings to the defaults and the validated schema.
- **Previous text:** no Hacker News keys.
- **New text:** `hn_min_points` (int ≥ 0, default 100) and `hn_max_stories` (int 1–1000,
  default 30), validated whichever source is selected.
- **Affected backlog tasks:** TASK-025
- **ADR impact:** none — implements ADR-0014.
- **Risk:** LOW — two inert keys; no adapter reads them yet.

### AMEND-2026-11-28-01

- **Version bump:** 1.20 → 1.21
- **Changed sections:** technical-spec §2.4, §9
- **Reason:** an owner decision (#210). The last open §9 item — prompts omit article URLs —
  is accepted as a known limitation rather than remediation work.
- **Previous text:** §9 listed "**Prompts omit article URLs**" as open, under "[OPEN -
  REQUIRES INPUT] Which of the remaining items are accepted as known limitations".
- **New text:** §2.4 states the limitation and why it stands (the URL alone adds little; C12
  is met by renderers; full-text fetching would be a change); §9 has no open items.
- **Affected backlog tasks:** none
- **ADR impact:** none — no behaviour changes.
- **Risk:** LOW — documentation only.

### AMEND-2026-11-27-17

- **Version bump:** 1.19 → 1.20
- **Changed sections:** technical-spec §2.5
- **Reason:** a defect fix (#202). The Slack footer credited Claude whatever `llm_provider`
  was set.
- **Previous text:** "The Slack footer is hard-coded to `"🤖 Curated by Claude"` regardless
  of the configured provider."
- **New text:** the footer credits Daily Scout; adapters are not told the provider.
- **Affected backlog tasks:** none
- **ADR impact:** none — the delivery interface is unchanged.
- **Risk:** LOW — one line of Slack output; snapshots updated for that line only.

### AMEND-2026-11-27-16

- **Version bump:** 1.18 → 1.19
- **Changed sections:** technical-spec §9
- **Reason:** a defect fix (#200). The `e2e` job exported three provider secrets that no
  test read, and ran tests the `test` job already runs on both Python versions.
- **Previous text:** §9.2 "The dedicated `e2e` CI job injects secrets no test consumes."
- **New text:** §9.2 moves to the resolved table. One open item remains: prompts omit
  article URLs, which is a product decision rather than a defect.
- **Affected backlog tasks:** none
- **ADR impact:** none
- **Risk:** LOW — the removed job was not a required check, and every test it ran still
  runs in `test`.

### AMEND-2026-11-27-15

- **Version bump:** 1.17 → 1.18
- **Changed sections:** technical-spec §1.2, §2.5, §5, §9
- **Reason:** a defect fix (#198). The email adapter always connected in plaintext and
  waited to negotiate STARTTLS, so `EMAIL_SMTP_PORT=465` — implicit TLS by assignment
  (RFC 8314) — timed out on every run.
- **Previous text:** "STARTTLS only" (§1.2); "`smtplib` + `starttls()`" (§2.5); "SMTP
  upgrades with `starttls()`" and "SMTP has no implicit-TLS path" (§5); §9.2.
- **New text:** port 465 connects with `SMTP_SSL` under the same verifying context and
  timeout; every other port uses STARTTLS as before. Selected by port, not by a new
  setting. §9.2 moves to the resolved table, leaving two open items.
- **Affected backlog tasks:** none
- **ADR impact:** none — no new configuration key; `EMAIL_SMTP_PORT` keeps its meaning.
- **Risk:** LOW — only port 465 changes, and it never worked before.

### AMEND-2026-11-27-14

- **Version bump:** 1.16 → 1.17
- **Changed sections:** technical-spec §2.5, §2.7, §9; api-contracts §4; data-model §3
- **Reason:** a defect fix (#196). Delivery adapters left an article out of the message when
  its category was neither `Tech` nor `Business`, although it was still delivered and
  recorded — so it was never shown and, being recorded, never sent again.
- **Previous text:** "silently dropped from the rendered body" (technical-spec §2.5); "any
  other category is dropped from the body" (api-contracts §4); "anything else is dropped
  from the body" (data-model §3); §9.1.
- **New text:** such articles render in a final *Other* section in all four adapters, as the
  period report already did. §9.1 moves to the resolved table, leaving three open items.
- **Affected backlog tasks:** none
- **ADR impact:** none
- **Risk:** LOW — output for `Tech` and `Business` articles is unchanged (snapshots pass);
  a message only gains a section it previously lost articles from.

### AMEND-2026-11-27-13

- **Version bump:** 1.15 → 1.16
- **Changed sections:** technical-spec §2.1, §9; api-contracts §1 (`check`)
- **Reason:** a defect fix (#189). `check` skipped `store`, and stopped at the first schema
  problem before checking adapter names.
- **Previous text:** "in two passes … only if the schema passes … **`store` is not
  checked**" (technical-spec §2.1, api-contracts §1); §9.5.
- **New text:** every problem in one run, `store` included; a key the schema flagged is not
  reported twice. §9.5 moves to the resolved table, leaving four open items — the four the
  baseline's §9 still carried before the accuracy pass.
- **Affected backlog tasks:** none
- **ADR impact:** none
- **Risk:** LOW — `check` reports more, never less; output for a valid config is unchanged.

### AMEND-2026-11-27-12

- **Version bump:** 1.14 → 1.15
- **Changed sections:** technical-spec §9; api-contracts §1 (`report`)
- **Reason:** a defect fix (#190, last of three PRs). `report` ended in a traceback for a
  config file that was not valid JSON and for an unknown `store` name.
- **Previous text:** api-contracts §1 "is not handled: it surfaces as a traceback"; §9.6.
- **New text:** both are one-line errors, exit 1. §9.6 moves to the resolved table; with it,
  every failure #190 listed is handled.
- **Affected backlog tasks:** none
- **ADR impact:** none
- **Risk:** LOW — the exit code was already 1.

### AMEND-2026-11-27-11

- **Version bump:** 1.13 → 1.14
- **Changed sections:** technical-spec §2.2, §2.6, §9; api-contracts §1 (`check`)
- **Reason:** a defect fix (#190, second of three PRs). Two `run` failures ended in a
  traceback: a configured `feed_path` naming no file, and a provider whose optional SDK is
  not installed. A `feed_path` naming a non-JSON file did the same; §9 had not listed it.
- **Previous text:** §2.6 "Exceptions outside that handled set still propagate as an
  unhandled traceback … `FileNotFoundError` … `ImportError`"; §9.6 listed both.
- **New text:** §2.2 checks `feed_path` at load, reported with schema problems; §2.6 handles a
  missing SDK, naming the extra. §9.6 keeps only the two `report` cases.
- **Affected backlog tasks:** none
- **ADR impact:** none
- **Risk:** LOW — both already exited 1; `check` now also catches the `feed_path` case.

### AMEND-2026-11-27-10

- **Version bump:** 1.12 → 1.13
- **Changed sections:** technical-spec §2.6, §4.3, §9; api-contracts §1
- **Reason:** a defect fix (#190, first of three PRs). A `StoreError` from recording a
  delivery, after the digest was sent, ended the run in a traceback.
- **Previous text:** §4.3 "ends the run with an unhandled `StoreError` naming the store";
  §2.6 and §9.6 listed it among the tracebacks.
- **New text:** it is a handled failure: logged as an error naming the store and warning that
  the articles may be delivered again, exit 1. §9.6 keeps the remaining four tracebacks.
- **Affected backlog tasks:** none
- **ADR impact:** none — satisfies ADR-0011 / `@AC-memory-8` (a store that cannot be written
  fails the run, naming the store)
- **Risk:** LOW — the exit code was already 1; only the report changes.

### AMEND-2026-11-27-09

- **Version bump:** 1.11 → 1.12
- **Changed sections:** technical-spec §2.1, §9; api-contracts §1
- **Reason:** a defect fix (#188). A path named by `--config` or `$DAILYSCOUT_CONFIG` that did
  not exist silently yielded the defaults; it is now an error.
- **Previous text:** "A named file that does not exist silently yields the defaults" (§2.1);
  "is not an error: the defaults are used silently" (api-contracts §1); §9 item 5.
- **New text:** only the implicit `config.json` may be absent; a named missing file fails with
  exit 1. §9 item 5 moves to the resolved table; items 6–7 become 5–6.
- **Affected backlog tasks:** none (TASK-006's "no config keeps working" still holds)
- **ADR impact:** none
- **Risk:** LOW — a user whose `--config` pointed at a missing file was getting the defaults;
  they now get an error naming the path.

### AMEND-2026-11-27-08

- **Version bump:** 1.10 → 1.11
- **Changed sections:** technical-spec header, §1, §2.1–§2.7, §3, §4, §5, §6, §7, §9;
  api-contracts §1–§5 (adds §3.5 `ArticleStore`); data-model §1–§3, §7
- **Reason:** no requirement changed. An independent audit of all three documents against the
  code found nearly sixty claims that were false or stale. Most were falsified by fixes —
  #63, #134, #135, #179 — whose PRs changed the code and not the spec; a few had survived
  every fold since the baseline ("no state of any kind between runs").
- **Previous text:** recoverable from the commits of this amendment; the denylist in
  `tests/test_spec_accuracy.py` names the eight most consequential.
- **New text:** each section describes the code as it runs. §9 gains three items (5–7) for
  defects the audit found — a missing named config silently yields defaults, `check` skips
  `store`, and five failures surface as tracebacks — rather than the spec describing intended
  behaviour.
- **Affected backlog tasks:** none
- **ADR impact:** none. api-contracts §3.4 (Registration) keeps its number because ADR-0010
  and the backlog cite it; `ArticleStore` is added as §3.5.
- **Risk:** LOW — documentation only. `test_spec_accuracy.py` now checks the classes of drift
  found here: extension methods and entry-point groups, §9 and section cross-references.

### AMEND-2026-11-27-07

- **Version bump:** 1.9 → 1.10
- **Changed sections:** technical-spec §2.4, §9; PRD §4 (NFR-001)
- **Reason:** a defect fix. §9.5 recorded that the Gemini SDK defaults to no timeout; the
  adapter now sets 600 seconds. With it, every network call the pipeline makes is bounded.
- **Previous text:** §9.5 "Gemini calls have no timeout."; NFR-001 "gap: Gemini".
- **New text:** §2.4 states each provider's request timeout; the §9 entry moves to the
  resolved table; NFR-001 lists the bound for every call.
- **Affected backlog tasks:** none
- **ADR impact:** none
- **Risk:** LOW — a Gemini request slower than 600 seconds now fails and is retried.

### AMEND-2026-11-27-06

- **Version bump:** 1.8 → 1.9
- **Changed sections:** technical-spec §1.2, §2.5, §9; PRD §4 (NFR-001)
- **Reason:** a defect fix. §9 recorded that `smtplib.SMTP` was constructed with no timeout;
  it now has 30 seconds per socket operation, like the webhooks.
- **Previous text:** §9.5 "The SMTP connection has no timeout."; NFR-001 "gap: SMTP".
- **New text:** §1.2 and §2.5 state the timeout; the §9 entry moves to the resolved table.
  Checking which calls NFR-001 now covers found one more gap: the Gemini SDK's default
  timeout is `None`. §9.5 records it and NFR-001 names it, rather than claiming the
  requirement met.
- **Affected backlog tasks:** none
- **ADR impact:** none
- **Risk:** LOW — a mail server slower than 30 seconds per operation now fails delivery
  instead of delaying it.

### AMEND-2026-11-27-05

- **Version bump:** 1.7 → 1.8
- **Changed sections:** technical-spec §1.2, §2.3, §5, §6, §9; PRD §4 (NFR-001)
- **Reason:** a defect fix, not a requirement change. NFR-001 already required that no
  source can hang a run; §9 recorded feed fetching as the gap. Feeds are now downloaded with
  a 10-second socket timeout and a 30-second overall deadline.
- **Previous text:** §2.3 "No network timeout is set."; §9.5 "No network timeout on
  `feedparser.parse`."; PRD NFR-001 "gap: technical-spec §9.15" (a stale reference).
- **New text:** §2.3 describes the bounded download; §9.5 now records the remaining gap,
  the SMTP connection; the resolved table gains the feed timeout.
- **Affected backlog tasks:** none
- **ADR impact:** none — follows the `requests`-with-timeout pattern delivery already uses
- **Risk:** LOW — a feed slower than 30 seconds is now skipped where it previously delayed
  the run.

### AMEND-2026-11-27-04

- **Version bump:** 1.6 → 1.7
- **Changed sections:** technical-spec §2.2, §2.4, §2.7; api-contracts §2; data-model §2.1;
  PRD US-004, US-005
- **Reason:** CHANGE-0004 delivered. The spec described `user_context` as the reader model,
  recorded reasoning as never rendered, and the PRD left the surfacing of reasoning open.
- **Previous text:** quoted in
  `docs/changes/archive/CHANGE-0004-reader-profile/spec-delta.md`.
- **New text:** §2.4 describes the profile and the neutral default; §2.2 its validation; §2.7
  reasoning in reports; api-contracts adds `profile` and deprecates `user_context`.
- **Affected backlog tasks:** TASK-020, TASK-021, TASK-022, TASK-023, TASK-024
- **ADR impact:** implements ADR-0013
- **Risk:** MEDIUM — a user-visible behaviour change: installs with no reader described are
  now scored with a neutral prompt instead of a Polish/European persona. Recorded as BREAKING
  in the CHANGELOG, and reversible from `config.example.json`.

**Also corrected:** §2.2's `_DEFAULT_CONFIG` table, labelled the complete set, listed 8 of 11
keys. The earlier stale-claim sweep searched for the phrase "8 keys" rather than checking the
table against the code, so it survived two folds; the table is now generated from the code.

### AMEND-2026-11-27-03

- **Version bump:** 1.5 → 1.6
- **Changed sections:** technical-spec §9
- **Reason:** #133 corrected the user documentation that §9 recorded as diverging from the
  code — `--verbose`, `retry_max_attempts`, `init` versus `config.example.json`, and
  `CLAUDE.md` naming a nonexistent model. The divergences no longer exist, so listing them as
  open would make §9 false.
- **Affected backlog tasks:** none
- **ADR impact:** none
- **Risk:** LOW — documentation only.

### AMEND-2026-11-27-02

- **Version bump:** 1.4 → 1.5
- **Changed sections:** technical-spec §2.2, §9; api-contracts §1 (`init`)
- **Reason:** §2.2 recorded the default config path as derived from `__file__` — accurate,
  but describing a bug: once installed, that path pointed inside the Python installation, so a
  `config.json` written by `dailyscout init` was never read. The code now uses the working
  directory, which `init` and the user documentation always assumed. Separately,
  api-contracts still said `init` writes "the 8 default keys"; there are 11.
- **Affected backlog tasks:** none
- **ADR impact:** none — a bug fix aligning code with documented behaviour
- **Risk:** LOW — a checkout run from the repository root resolves the same file as before;
  only installed users see a change, and for them it is the fix.

### AMEND-2026-11-27-01

- **Version bump:** 1.3 → 1.4
- **Changed sections:** technical-spec §9
- **Reason:** #143 resolved two entries §9 listed as open — the test suite could reach real
  provider APIs, and `tests/test_sources_rss.py` imported the package under a second name.
  Leaving them would make §9 state things that are no longer true.
- **New text:** both moved to §9's resolved table; remaining entries renumbered 1–10.
- **Affected backlog tasks:** none
- **ADR impact:** none
- **Risk:** LOW — documentation only.

### AMEND-2026-09-16-02

- **Version bump:** 1.2 → 1.3
- **Changed sections:** technical-spec §2.1, §2.7 (new); api-contracts §1
- **Reason:** CHANGE-0003 delivered. The spec described no reporting capability, and
  `delivered_between` had no caller.
- **Previous text:** quoted verbatim in
  `docs/changes/archive/CHANGE-0003-period-reports/spec-delta.md`.
- **New text:** §2.7 describes reporting; §2.1 and api-contracts §1 document the commands.
- **Affected backlog tasks:** TASK-016, TASK-017, TASK-018, TASK-019
- **ADR impact:** implements ADR-0012 (accepted 2026-09-16)
- **Risk:** LOW — purely additive. No existing command changed behaviour, no rendered digest
  payload moved, and the store gained no column. A user who never runs `report` sees nothing
  different.

**Also corrected, beyond CHANGE-0003's stated scope:** §2.1 claimed the CLI had "two
commands" and that `init` writes "8 `_DEFAULT_CONFIG` keys". Both were falsified by earlier
milestones — `check` shipped in M0 and was never folded into the CLI section, and the default
config has grown to 11 keys. Recorded here as factual corrections rather than requirement
changes, and found by auditing the spec against the running tool rather than by reading it.

### AMEND-2026-09-16-01

- **Version bump:** 1.1 → 1.2
- **Changed sections:** technical-spec §2.3, §4.1, §4.2, §4.3 (new); data-model §5, §6;
  api-contracts §2
- **Reason:** CHANGE-0002 delivered. The spec stated that deduplication held "within one
  invocation only" and that there was "no persistence: no database, no cache, no file store".
  Both are now false.
- **Previous text:** quoted verbatim in
  `docs/changes/archive/CHANGE-0002-article-store/spec-delta.md`.
- **New text:** §4.3 describes the store, its retention and its failure modes; data-model §5
  and §6 become retention and schema versioning.
- **Affected backlog tasks:** TASK-008 … TASK-013, TASK-015
- **ADR impact:** implements ADR-0011 (accepted 2026-09-16)
- **Risk:** MEDIUM — a user-visible behaviour change (articles are no longer re-delivered)
  and a new failure mode (an unusable store fails the run). Both are recorded in the
  CHANGELOG. No rendered output changed; delivery snapshots are unmodified.

### AMEND-2026-09-12-01

- **Version bump:** 1.0 → 1.1
- **Changed sections:** technical-spec §2.2, §2.3, §2.4, §2.5, §2.6, §3.1, §3.4, §9;
  api-contracts §2, §3.4
- **Reason:** CHANGE-0001 delivered. The baseline recorded three hard-coded `if/elif`
  dispatch chains, silent fallbacks to Claude and Slack, an unselectable source adapter, and
  no configuration validation. All four statements are now false, so leaving them would make
  the spec describe a system that no longer exists — the drift the baseline was written to end.
- **Previous text:** see `docs/changes/archive/CHANGE-0001-plugin-registry/spec-delta.md`,
  which quotes every replaced passage verbatim.
- **New text:** as applied to `docs/spec/`; §3.4 now documents the registry, entry-point
  groups, package-relative targets, and the raise-on-unknown-name contract.
- **Affected backlog tasks:** TASK-001, TASK-002, TASK-003, TASK-004, TASK-005, TASK-006,
  TASK-007, TASK-014
- **ADR impact:** ADR-0002 superseded by ADR-0010 (already recorded; this amendment
  implements it)
- **Risk:** MEDIUM — two user-visible breaking changes (unknown `llm_provider` and
  `delivery_platform` now fail instead of defaulting), both recorded in the CHANGELOG. No
  rendered output changed; the delivery snapshots are unmodified.

**Also corrected in §9** (factual corrections, not requirement changes): five entries the
baseline listed as open defects have been resolved — the unrunnable wheel and the `0.1.0`
version (#134), unescaped email HTML (#135), ADR-0002's unbuilt architecture, and
documentation keys reaching the runtime config. They are recorded as resolved rather than
deleted, and the remaining entries are renumbered 1–12.

---

## Amendment Template

When adding an amendment, copy this block into the changelog and fill it in:

```
### AMEND-[YYYY-MM-DD]-[SEQ]
- **Version bump:** 0.x → 0.y
- **Changed sections:** §[x.x], §[y.y]
- **Reason:** [Why this change was needed]
- **Previous text:** [Exact quote of what was replaced]
- **New text:** [Exact replacement text]
- **Affected backlog tasks:** TASK-[XXX], TASK-[YYY]
- **ADR impact:** [None / ADR-XXXX superseded by ADR-YYYY]
- **Risk:** [LOW / MEDIUM / HIGH — regression risk to completed tasks]
```

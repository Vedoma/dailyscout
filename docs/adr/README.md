# Architecture Decision Records

This directory contains Architecture Decision Records (ADRs) for Daily Scout.

We use [MADR](https://adr.github.io/madr/) (Markdown Any Decision Records) format.

## Index

| ADR | Title | Status |
|-----|-------|--------|
| [0000](0000-template.md) | Template | - |
| [0001](0001-apache2-licensing.md) | Apache 2.0 Licensing with Separate Premium Repository | accepted |
| [0002](0002-plugin-architecture.md) | Plugin Architecture for Extensibility | superseded by ADR-0010 |
| [0003](0003-llm-adapter-pattern.md) | LLM Adapter Pattern and Provider Selection | accepted |
| [0004](0004-delivery-adapter-pattern.md) | Delivery Adapter Pattern and Platform Selection | accepted |
| [0005](0005-click-cli-entry-point.md) | Click CLI as the Package Entry Point and JSON as the Config Format | accepted |
| [0006](0006-per-task-model-routing.md) | Per-task Model Routing via model_filter and model_summarize | accepted |
| [0007](0007-documentation-tooling.md) | MkDocs Material as Documentation Tooling | accepted |
| [0008](0008-pypi-publishing-strategy.md) | PyPI Publishing via OIDC Trusted Publishers | accepted |
| [0009](0009-container-strategy.md) | Dual-Registry Container Strategy with Multi-Arch Builds | accepted |
| [0010](0010-plugin-registry.md) | Lazy Plugin Registry with Entry-Point Discovery | accepted |
| [0011](0011-article-store.md) | SQLite Article Store Behind a Swappable Interface | accepted |
| [0012](0012-report-rendering.md) | Reports Render to Markdown and Reuse Delivery Transport | accepted |
| [0013](0013-reader-profile.md) | A Structured Reader Profile Replaces `user_context` | accepted |
| [0014](0014-hackernews-source.md) | Hacker News Source via the Algolia Search API | accepted |
| [0015](0015-combined-sources.md) | `source` Accepts a List; Sources Are Merged Before Scoring | accepted |
| [0016](0016-reddit-source-deferred.md) | No Built-in Reddit Source While Reddit's API Is Approval-Gated | accepted |
| [0017](0017-article-text.md) | Optional Article Text for Summaries, Fetched After Scoring | accepted |
| [0018](0018-semver-public-surfaces.md) | Semantic Versioning for the Public Surfaces from 0.5.0 | accepted |
| [0019](0019-untrusted-source-content.md) | Untrusted Source Content Is Marked in Prompts, Bounded in Answers, Escaped in Output | accepted |
| [0020](0020-llm-usage-reporting.md) | LLM Adapters Report Token Usage; the Run Logs It | accepted |
| [0021](0021-relevance-evaluation.md) | Relevance Is Measured by an Opt-in, Labelled Evaluation | accepted |
| [0022](0022-category-string-contract.md) | `category` Stays a String with Three Meaningful Values | accepted |
| [0023](0023-knowledge-base-format.md) | The Knowledge Base — Extracted Mentions in the Store, Rendered to Plain Markdown | accepted |
| [0024](0024-asking-the-knowledge-base.md) | Asking the Knowledge Base — Retrieval in Code, One Cited Answer, a CLI Command and a Read-Only MCP Server | accepted |
| [0025](0025-scheduled-delivery.md) | Collecting Every Run, Delivering on a Schedule | accepted |
| [0026](0026-run-cost.md) | What Daily Scout Costs — Reader's Prices, a Usage Ledger and `dailyscout cost` | accepted |
| [0027](0027-publication-sources.md) | Substack, YouTube and Blogs — Feeds First, Text Kept, Videos Watched on Request | accepted |
| [0028](0028-x-source.md) | X as a Source — the Official Pay-per-Use API, Accounts by Id, a Monthly Budget | accepted |
| [0029](0029-price-suggestions.md) | Suggested Prices — `dailyscout prices suggest` Reads a Community List on Request | accepted |
| [0030](0030-research-papers.md) | Research Papers — Disciplines From a Shipped Catalog, Read From arXiv, HAL and Crossref | accepted |
| [0031](0031-knowledge-base-coverage.md) | Knowledge-Base Coverage and Key Information — Kept Articles, Topics and Places | accepted |
| [0032](0032-research-answers.md) | Research Answers — a Planned Search, Figures by Code, Sections and Suggestions, and `kb trends` | accepted |
| [0033](0033-feed-collections.md) | Feed Collections — Named, Checked Feed Sets Shipped With the Package | accepted |
| [0034](0034-stakes-and-impact.md) | Stakes and Impact — What an Article Means for What the Reader Declared, on Checked Evidence | accepted |
| [0035](0035-alerts.md) | Alerts — Only a Confirmed Direct Impact Interrupts, and Runs May Be Frequent | accepted |
| [0036](0036-coverage-and-impact-on-request.md) | Accountable Silence — Every Run Records What It Checked, and Impact Is Answered on Request | accepted |
| [0037](0037-citation-support-evaluation.md) | Citation Support Is Measured by an Opt-in Evaluation Whose Judge Is Checked Against Human Labels | proposed |

## Creating a New ADR

1. Copy `0000-template.md` to `NNNN-title.md`
2. Fill in the template, keeping the YAML front matter
3. Set status to `proposed`
4. Add a row to the Index above — `spec-lint` fails if an ADR has no registry row
5. Submit PR for discussion (one ADR per PR)
6. A maintainer comments `/adr accept` on the PR to record the decision

## Status format

Two formats coexist, deliberately:

- **ADR-0001..0009** use a plain `## Status` section. They were accepted before the
  SDD scaffold was adopted and are immutable (constitution C4), so they are **not**
  migrated — rewriting a settled decision to suit tooling is exactly what C4 forbids.
- **ADR-0010 onward** use YAML front matter plus a `## Status history` log. This is
  what the `/adr accept|reject|deprecate` PR-comment automation
  (`.github/workflows/adr-status.yml`) reads and updates.

Filenames use the `NNNN-title.md` form throughout; `spec-lint` and the automation are
adapted to it rather than the ADRs being renamed.

## On the docs site

The documentation site publishes these ADRs under *Architecture → Decision Records*.
`docs/mkdocs/adr` is a symlink to this directory, so each ADR exists once and is read by
both GitHub and MkDocs, and this README is the site's ADR index too — there is no second
table to keep in step. Add new ADRs here; nothing under `docs/mkdocs/` needs touching.

## Lifecycle

```
proposed → accepted → [deprecated | superseded]
         ↘ rejected
```

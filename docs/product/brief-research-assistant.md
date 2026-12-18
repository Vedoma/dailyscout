# Product Brief — Direction After M11: A Research Assistant

**Version:** 0.1 | **Date:** 2026-12-17 | **Author:** Vedoma
**Status:** Accepted direction (2026-12-17)
**Parent:** [`brief-knowledge-base.md`](./brief-knowledge-base.md), whose outcome 5
("questions get grounded answers") this extends

> **Scope (constitution C11).** This covers the Apache 2.0 core only: one configuration, one
> reader or one shared team context, self-hosted.
>
> **Status.** The owner set this direction on 2026-12-17 and asked for it to be delivered
> without stopping for each decision ("Don't wait on me with anything"). It frames the
> problem; ADR-0031, ADR-0032 and ADR-0033 decide the design, and milestone M12 plans the
> work.

## Problem Statement

The owner's words, 2026-12-17: Daily Scout should "collect data from various sources,
supplement the knowledge base with key information, and be able to respond and provide
suggestions" to questions such as:

- *What are the current trends in veterinary medicine; what is gaining popularity in pet
  health care?*
- *Which direction is the use of artificial intelligence in healthcare taking in different
  regions of the world, and which of these developments can I apply in Europe, given the
  regulatory landscape?*

What M5–M11 deliver falls short of these questions in four ways:

- **The knowledge base sees only the digest.** `kb build` extracts from delivered articles,
  about `top_n_stories` a run. A run scores many more articles as relevant and forgets
  them. A question about a field gets answered from a sample of a sample.
- **It keeps names, not substance.** Extraction records the organisations an article
  concerns and which profile interests it matches. It does not record what the article is
  about (a treatment, a technology, a rule) or where it happens. Neither "what is gaining
  popularity" nor "in different regions" can be read from what is stored.
- **Asking matches words, answers briefly, and never advises.** Retrieval is BM25 over the
  question's own words, so "pet health" misses "companion animals" and "canine". An answer
  is at most 12 sentences from at most 20 articles, with no sense of time or place. It
  cannot say what is *rising*, and it has no place for a suggestion.
- **The bundled sources are tech and business news.** A reader following veterinary
  medicine or health AI and its regulation must find, check and maintain every feed
  themselves.

## Target User

The sector watcher of the parent briefs, now explicitly **a reader who follows more than one
field** (here: veterinary medicine and AI in healthcare), and who wants to *ask*, not only
read: a consultant, an analyst, a founder, a clinician with an interest in innovation.

## Value Proposition

> For **a reader who follows a field over months**, Daily Scout becomes a **research
> assistant**: it reads widely every day, keeps what matters as structured knowledge, and
> answers questions about trends and regions with **findings that cite their sources** and
> **suggestions that say what they rest on**.

## Success Outcomes

1. **Coverage:** the knowledge base can learn from every article a run judged relevant,
   not only from the digest, at a cost the reader bounds.
2. **Key information:** each article's topics and places are kept, so trends and regions
   can be computed, not guessed.
3. **Trends without a model:** "what is rising" is answered by counting, from the store,
   with the articles behind each count.
4. **Research answers:** a question is understood (synonyms, regions, time frame) before
   the store is searched. The answer is organised in sections, balanced across the regions
   asked about, states what it is based on, and may end with suggestions, each citing the
   articles it builds on (C12).
5. **Sources for the field:** verified feed collections for health AI, health regulation
   and veterinary medicine ship with the tool.

## Explicit Out-of-Scope

- **Advice the sources do not support.** A suggestion is an inference from cited articles,
  labelled as such, never legal, medical or veterinary advice and never a claim without a
  source.
- **Embeddings and vector databases.** They would need a second provider or a local model
  for every reader; retrieval stays in code (ADR-0024), helped by one planning call.
- **A chat interface or conversation memory.** One question, one answer. A connected agent
  can hold a conversation over the MCP server.
- **Re-extracting articles already extracted.** New kinds of key information apply to
  articles extracted from M12 on.

## What comes next

ADR-0031 (coverage and key information), ADR-0032 (research answers and trends) and
ADR-0033 (feed collections), then milestone M12 in `docs/plan/milestones.md`.

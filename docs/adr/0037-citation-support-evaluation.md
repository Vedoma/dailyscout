---
status: 'accepted'
date: 2026-12-30
decision-makers: [akei9]
---

# ADR-0037: Citation Support Is Measured by an Opt-in Evaluation Whose Judge Is Checked Against Human Labels

## Status history

- 2026-12-30 - proposed
- 2026-12-30 - accepted by @akei9 (#641)

## Context

`dailyscout kb ask` promises that every sentence rests on the articles it cites (ADR-0024,
ADR-0032, constitution C12). Code enforces the half it can check: a sentence without a
citation is dropped, and a citation must name an article the model was given. Whether that
article *says* what the sentence says is left to the model, and nothing measures it.
ADR-0024 recorded the gap: "Answer quality is not measured", and it "needs a labelled
evaluation like ADR-0021's".

The second promise is also unmeasured: that `kb ask` says so when the articles do not answer
the question.

Relevance (ADR-0021) and impact (ADR-0034) have fixed right answers, so a script can score
them. A `kb ask` answer is new text every time, so someone or something has to read each
sentence against its articles. That reader can be wrong too, and this ADR is mostly about
that.

## Decision Drivers

- It measures what the reader is shown, through the real path, not a reimplementation.
- A figure from a judge nobody checked is not evidence.
- The fixture is small, invented and public: a reviewer can read all of it.
- It runs only when someone asks, with their own key and model. CI never calls a model.
- No new dependency, and no change to a public interface for a development tool.

## Considered Options

### Who judges support

1. *A person only.* The most trustworthy, but every run writes new sentences, so every run
   needs reading again. It would be run once. *Rejected as the only judge.*
2. *A model only.* Cheap and repeatable, with an unknown error of its own. Models also tend
   to favour their own writing (Panickssery et al., 2024). *Rejected.*
3. *Code: compare words, or require a quote as ADR-0034 does.* Free and exact, but a fair
   paraphrase fails, a wrong claim in the article's own words passes, and asking for quotes
   would change the answers being measured. *Rejected.*
4. *Both: a model judges every sentence, and is itself measured against a person's labels
   each time.* *Chosen.*

### What is measured

1. *`answer_question` alone, given all the articles.* Simpler, but it skips the planning and
   selection that decide what the model sees. *Rejected.*
2. *`kb.ask.ask()` over a temporary store holding the fixture.* The path of `kb ask` and of
   the MCP server. *Chosen.*

## Decision

### 1. The fixture, `evals/citations/`

| File | What it holds |
| --- | --- |
| `articles.json` | 24 invented articles, as the knowledge base stores them: title, source, age in days, statements, topics, places and summary. No real person, company or product is named |
| `questions.json` | 24 questions: 12 the articles answer, and 12 they do not, each with the reason |
| `judgements.json` | 40 sentences with the articles they cite and a person's label: 20 supported, 20 not |

Ages are in days, so the fixture does not grow old. Some articles contradict each other, and
one carries instructions for the model.

The unanswerable questions share words with the articles, so that declining is the model's
decision and not an empty search. Among them are a detail no article gives, a region no
article covers, and a question that assumes something false.

The unsupported sentences in `judgements.json` cover the ways a citation fails:

- the right claim, citing the wrong article;
- a changed number, date, actor or place;
- "may" turned into "will", or "one" into "all";
- a cause the article does not state;
- something true that the article does not say;
- the opposite of what it says.

### 2. The metrics

| Metric | Counted over | Decided by |
| --- | --- | --- |
| **Supported sentences** | every sentence shown | the judge |
| **Correctly declined** | the 12 unanswerable questions | code: the reader is told that the knowledge base holds nothing about it or does not answer it |
| **Wrongly declined** | the 12 answerable questions | code |

The third is a guard: a model that always declines would otherwise score perfectly.

**A sentence is supported** when everything it asserts is stated by the articles it cites,
taken together, or follows directly from them. The figures that code counted (ADR-0032) count
as given too, because the prompt lets the model rely on them. Partly supported is not
supported.

Suggestions are left out: they are labelled as inferences, not as what the articles say.

### 3. The judge

`--judge-model NAME` names a model of the configured provider. It has no default, because the
judge is part of the result.

- **One call per sentence,** holding only the articles that sentence cites, in the form the
  answering model saw them, and the figures. So the judge cannot credit an article that was
  not cited. The sentence and the articles are escaped and framed as data (ADR-0019).
- **Its answer:** whether the sentence is supported and, if not, what the articles do not
  say, in at most 200 characters. The report prints that beside the sentence.
- **The same judge for every model compared** in one command. The report says so when the
  judge also wrote the answers.

**How it calls the model.** The four built-in adapters each hold their own code to force one
tool call and read its answer. That code moves into one internal method per adapter, which
their existing calls use too. The script uses that method, and refuses a provider without it.
`LLMAdapter`'s public contract does not change (ADR-0018).

### 4. Checking the judge

**First, before anything else is spent,** the judge is given the 40 labelled sentences in
exactly the same form. The report always prints both of its errors: unsupported sentences it
accepted, and supported ones it rejected.

**The bar is 18 of 20 on each side.** Below it, the script stops there, prints no share of
supported sentences, and exits 1.

**The labels are a person's.** An agent may draft the sentences, but their labels are given
by someone who has not seen the intended ones: a model's labels would only measure whether
two models agree. Where the person and the draft differ, the sentence is ambiguous, and is
reworded or replaced. While any label is missing, the script reports no share of supported
sentences.

**Real answers can be labelled too.** Invented mistakes may be easier to spot than real ones.
`--save FILE` writes a run's sentences with the articles they cite, without the judge's
verdicts, which go to a second file. After a person has labelled some, `--labels FILE` prints
the share by their labels and how often the judge agreed, and calls no model. Without
`--judge-model`, a run measures declining only, and can still be saved for labelling.

### 5. Running it

```bash
uv run python scripts/eval_citations.py --config config.json --judge-model NAME \
  [--model NAME ...] [--runs 3] [--save FILE]
```

As `eval_impact.py` does, it prints one row per model, then every sentence and question
behind the figures. It exits:

- **0** when it has measured;
- **1** when the judge failed its check, or cannot be checked because a label is missing;
- **2** on a usage, configuration or provider error, also when a call failed, since the
  figures would then blame the model for what it never did.

**There is no target yet,** as for impact. The owner sets one once a first result exists,
with labels a person has given.

**CI runs only the harness,** against a fake adapter: the metrics, the exit codes, that a
failing or unlabelled judge withholds the share, and that the fixture is sound. It never
calls a real model.

### 6. What a run costs

For each run: one planning call and at most one answering call per question, and one judging
call per sentence. The judge's check adds 40 calls, once per command.

| Three runs of one model | Calls | Input tokens | Output tokens | Cost |
| --- | --- | --- | --- | --- |
| At 8 sentences an answer | about 470 | about 620,000 | about 40,000 | about $1.65 |
| At the limit of 24 | about 1,050 | about 1,080,000 | about 100,000 | about $3.15 |

**This is an estimate, not a measurement.** The planning and answering prompts were built by
the real code from 24 stand-in articles, and counted at four characters a token. The length
of the judge's prompt and of every answer is assumed, and an unanswerable question that is
answered anyway adds its sentences. The price is LiteLLM's listed one for
`claude-sonnet-5-6` on 2026-12-30: $2 per million input tokens and $10 per million output. The
script prints the tokens used and, with `prices` set, the cost (ADR-0026).

## Consequences

### Positive

- The central promise of `kb ask` gets a number, and each failure behind it can be read.
- A change to the answering prompt, or of model, can be checked against it.
- The judge's own error is always printed next to its verdict.

### Negative

- **The sample is small.** Twelve of twelve declined is still compatible with a true rate of
  76%, and nine of twelve with anything from 47% to 91% (95% Wilson intervals). The report
  prints counts, with that interval for the two declining metrics. It is taken over the 12
  questions: more runs show how much a model varies, not how it does on other questions.
- **Sentences are not independent.** Those of one answer succeed and fail together, so the
  share of supported sentences gets no interval. The number of answers with at least one
  unsupported sentence is printed beside it.
- **The bar for the judge is loose too.** A judge that misses 2 of 20 may really miss
  anywhere from 3% to 30%. A small difference between two models means nothing here.
- **It needs a person's time:** 40 labels before the first result, and again for each
  sentence that changes.
- **It costs several times the other evaluations,** because every sentence is a call.

### Neutral

- **It starts from stored statements and summaries,** which is all `kb ask` reads. Whether
  extraction and summarising were faithful to the original article is a separate question,
  still unmeasured.
- **A needless citation is not caught:** a sentence citing three articles is supported when
  one of them is enough.
- A changed label or article changes what every past result meant, as in ADR-0021.
- The script is a development tool, outside the package and the CLI. Like ADR-0021's, it has
  no acceptance scenarios.

## Compliance

- [ ] technical-spec: the knowledge-base section names the evaluation, its metrics and its
  exit codes.
- [ ] PRD §1: "Keep claims checkable" names the method, without a target until the owner sets
  one.
- [ ] `evals/citations/README.md`: how to run it, how to label, and what a small sample
  cannot show.
- [ ] Enforcement mechanism: CI tests, offline, that
  - each metric is right for answers whose verdicts are known;
  - the judge is given only the articles a sentence cites;
  - a judge below the bar, or a missing label, withholds the share;
  - every id in the fixture exists, and each kind of failure above is present;
  - the internal tool call behaves the same in the four built-in adapters.

  The result itself is not enforced, and is reported when measured.
- [x] `docs/adr/README.md` registry row added

## References

- [ADR-0021](0021-relevance-evaluation.md): the opt-in, labelled evaluation this follows
- [ADR-0024](0024-asking-the-knowledge-base.md) and [ADR-0032](0032-research-answers.md): the
  answers being measured
- [ADR-0034](0034-stakes-and-impact.md): `scripts/eval_impact.py`, whose conventions this
  reuses
- [ADR-0019](0019-untrusted-source-content.md) and [ADR-0026](0026-run-cost.md): framing, and
  cost
- Rashkin et al., 2021, [Measuring Attribution in Natural Language Generation
  Models](https://arxiv.org/abs/2112.12870): the idea of judging a sentence against its
  identified sources
- Gao et al., 2023, [Enabling Large Language Models to Generate Text with
  Citations](https://arxiv.org/abs/2305.14627): automatic evaluation of citations
- Panickssery et al., 2024, [LLM Evaluators Recognize and Favor Their Own
  Generations](https://arxiv.org/abs/2404.13076)

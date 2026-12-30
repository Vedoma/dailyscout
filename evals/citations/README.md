# Citation evaluation

Measures what `dailyscout kb ask` promises: that the articles a sentence cites support it,
and that it says so when they do not answer the question. Decided in
[ADR-0037](../../docs/adr/0037-citation-support-evaluation.md), with the method of
[ADR-0021](../../docs/adr/0021-relevance-evaluation.md).

| File | What it holds |
| --- | --- |
| `articles.json` | 24 invented articles as the knowledge base stores them: statements and a summary each. No real person, company or product is named |
| `questions.json` | 24 questions: 12 the articles answer, and 12 they do not, each with the reason |
| `judgements.json` | 40 sentences with the articles they cite, to check the judge with |

**The 40 sentences have no labels yet, so no support can be measured yet.** Until a person
has labelled them, the script measures only what a model declines.

## Run it

It calls your configured model, with your credentials, so it costs money. It never runs in
CI, and uses a temporary store: yours is neither read nor changed.

```bash
# what the model declines, and nothing else
uv run python scripts/eval_citations.py --config config.json --runs 3

# also whether its citations hold, as judged by a model you name
uv run python scripts/eval_citations.py --config config.json --judge-model claude-opus-5-6 --runs 3

# compare two models, with the same judge
uv run python scripts/eval_citations.py --config config.json --judge-model claude-opus-5-6 \
  --model claude-sonnet-5-6 --model claude-haiku-5-5
```

The judge is a model of the same provider. Choose another than the one it judges: models
tend to favour their own writing, and the report says when they are the same.

It prints one row per model, then each sentence and question behind the figures:

| Column | What it counts |
| --- | --- |
| Supported sentences | Sentences shown to the reader whose cited articles say what they say, according to the judge. Suggestions are left out: they are inferences |
| Answers with an unsupported one | How many answers hold at least one such sentence |
| Correctly declined | Of the 12 questions the articles do not answer, those the model declined |
| Wrongly declined | Of the 12 they do answer, those it declined all the same |

It exits 0 when it has measured; 1 when the judge failed its check, or cannot be checked
because a label is missing; and 2 on an error, also when a call failed: the figures would
then blame the model for what it never did. There is no target yet, because no result has
been recorded.

**What it costs.** Checking the judge takes 40 calls. Then each run of each model takes up to
48 calls to plan and answer, and one per sentence. Three runs of one model come to about 470
calls, 480,000 input tokens and 41,000 output tokens, if an answer has 8 sentences: about
$1.40 at the listed prices of `claude-sonnet-5-6` on 2026-12-30. That is an estimate: the
prompts are measured, at four characters a token, and the length of the answers is assumed.
The script prints the tokens really used and, with
[`prices`](../../docs/mkdocs/reference/configuration.md) set, the cost.

## The judge is checked first

Before anything else, the judge reads the 40 sentences in `judgements.json`. It must get at
least 18 of the 20 supported ones right, and 18 of the 20 others. If it does not, the script
stops there and reports no support. Both of its errors are always printed.

### Labelling the 40 sentences

The labels must be a person's: a model's would only show that two models agree. For each
sentence, read the articles it cites in `articles.json`, and nothing else, then set
`supported`:

- **`true`** when everything the sentence says is stated by those articles, taken together,
  or follows directly from them. The wording may differ;
- **`false`** otherwise, also when only one detail is missing, and also when you know that the
  sentence is true but the articles do not say it.

The judge also sees the figures `kb ask` counts, such as *Based on 24 articles: Europe 17,
North America 2 …*. A sentence may rest on those too.

Decide before you ask anyone what was intended. Where your label differs from the intended
one, the sentence is ambiguous, and is reworded or replaced. Once all are labelled, each
unsupported sentence also gets `fails`, the way in which its citation fails:
`wrong_article`, `changed_fact`, `overstated`, `invented_cause`, `true_but_absent` or
`opposite`.

### Labelling real answers

Invented mistakes may be easier to spot than real ones. `--save run.json` keeps the sentences
of a run, and puts the judge's verdicts in `run.judge.json`, so that you do not see them while
you label. Set `supported` in `run.json` for as many as you like, then:

```bash
uv run python scripts/eval_citations.py --labels run.json
```

It prints the share by your labels and how often the judge agreed, and calls no model. A file
that exists is never overwritten.

## What the figures cannot tell you

- **The sample is small.** 12 of 12 declined still allows a true rate of 76%, and 9 of 12
  anything from 47% to 91%. More runs show how much a model varies, not how it does on other
  questions.
- **A judge at the bar may miss anywhere from 3% to 30%** of the unsupported sentences. A
  small difference between two models means nothing here.
- **It starts from the stored statements and summaries,** which is all `kb ask` reads.
  Whether those are faithful to the original article is not measured.
- **A needless citation is not caught.** A sentence citing three articles is supported when
  one of them is enough.
- **A question with a false premise counts as declined only when the model declines it.** An
  answer that corrects the premise counts as answered, so read the questions listed below the
  table.

A changed label, sentence or article changes what every past result meant. Record the change
in the pull request that makes it.

# Relevance evaluation

Measures whether a reader profile makes scoring more relevant to that reader — PRD
Objective 3, decided in [ADR-0021](../../docs/adr/0021-relevance-evaluation.md).

| File | What it holds |
| --- | --- |
| `articles.json` | 30 invented news items; no real company is named |
| `profiles.json` | Two contrasting readers, each a valid `profile` |
| `labels.json` | For each profile, the ids of the articles relevant to that reader |

## Run it

It calls your configured model, with your credentials, so it costs money: about 18 scoring
calls per run with the default `batch_size`.

```bash
uv run python scripts/eval_relevance.py --config config.json --top-n 5 --runs 3
```

It prints precision@N for each profile, without and with the profile, and exits 0 when
every profile beats the baseline (the target), 1 when one does not, and 2 on an error. A
batch the provider fails is skipped by the adapter, as in a real run, and shows up as
lower precision rather than an error.

## The labels

The labels are one person's judgement and the result is only as good as they are. Review
them before quoting a result, and record any change to them in the pull request that makes
it: a changed label changes what every past result meant.

Articles a01–a08 concern European fintech, a09–a16 cloud infrastructure, a17–a18 both, and
a19–a30 neither (general-interest technology and business news, there to compete for the
baseline's attention).

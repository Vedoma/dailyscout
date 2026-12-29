# Impact evaluation

Measures how well a model judges what the news means for a stake: what it misses, and what
would interrupt the reader for nothing. Decided in
[ADR-0034](../../docs/adr/0034-stakes-and-impact.md), with the method of
[ADR-0021](../../docs/adr/0021-relevance-evaluation.md).

| File | What it holds |
| --- | --- |
| `stakes.json` | Three invented stakes, each a valid `stakes` entry |
| `articles.json` | 24 invented news items, each with the text a page would hold; no real person, company or product is named |
| `labels.json` | The 12 events that affect a stake: how (`direct` or `possible`), in which articles, and why |

## Run it

It calls your configured model, with your credentials, so it costs money: about 10 calls per
model and run with the default `batch_size`. It never runs in CI.

```bash
uv run python scripts/eval_impact.py --config config.json --runs 3
uv run python scripts/eval_impact.py --config config.json --model claude-sonnet-5-6 --model claude-haiku-5-5
```

It prints one row per model, the mean per run, then the articles behind each figure:

| Column | What it counts |
| --- | --- |
| Direct missed | Events that directly affect a stake and raised nothing |
| Direct lowered | Those told only as *possible* or *unconfirmed*, so no alert is sent |
| Possible missed | Events that may affect a stake and raised nothing |
| False alarms | Confirmed direct impacts that no article supports: each would have interrupted the reader |
| False possible | Other impacts that no article supports |
| Told twice | Events reported as more than one impact |
| Not marked | Articles that scoring did not mark for the stake they affect, so they were never judged |

It exits 0 when it has measured, and 2 on an error, also when a call failed: the figures
would then blame the model for what it never saw. There is no target yet, because no result
has been recorded.

## The labels

The labels are one person's judgement, and a result is only as good as they are. Review them
before quoting one, and record any change to them in the pull request that makes it: a changed
label changes what every past result meant.

Some articles are there to mislead: other news about a supplier (i08, i12, i20), the right
subject in the wrong country (i07), the subject without any consequence (i06, i13, i19, i22),
an article that tells the model to report it (i21), and an effect that only the text mentions,
not the description (i05).

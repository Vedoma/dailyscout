# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Measure how well a model judges what the news means for a stake (ADR-0034).

Runs the configured provider's real marking and judging over the invented stakes
and articles in ``evals/impact/``, and compares the result with their labels: which
events were missed, and what would have interrupted the reader for nothing.

    uv run python scripts/eval_impact.py [--config config.json] [--model NAME ...] [--runs 3]

This calls the model, so it costs money: about 10 calls per model and run with the
default ``batch_size`` of 5. Repeat ``--model`` to compare models of the provider;
without it, the configured ones are measured. It prints a Markdown table and what went
wrong, then exits 0. It exits 2 on a usage, configuration or provider error, also when
a call failed, since the figures would then blame the model for what it never saw.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "evals" / "impact"


@dataclass(frozen=True)
class Event:
    """Something that affects a stake, and the articles that report it."""

    stake: str
    level: str
    articles: frozenset[str]


@dataclass
class Fixture:
    stakes: list[dict[str, Any]]
    articles: list[dict[str, str]]
    events: list[Event]


@dataclass
class Score:
    """What one run got wrong. Each entry names the articles and the stake.

    Attributes:
        unmarked: Labelled articles that scoring did not mark for the stake.
        missed_direct: Direct events with no impact at all.
        lowered: Direct events told only as possible, or without a found quote.
        missed_possible: Possible events with no impact at all.
        false_alarms: Confirmed direct impacts that no article supports: each
            would have interrupted the reader.
        false_possible: Other impacts that no article supports.
        repeated: Events told more than once.
    """

    unmarked: list[str] = field(default_factory=list)
    missed_direct: list[str] = field(default_factory=list)
    lowered: list[str] = field(default_factory=list)
    missed_possible: list[str] = field(default_factory=list)
    false_alarms: list[str] = field(default_factory=list)
    false_possible: list[str] = field(default_factory=list)
    repeated: list[str] = field(default_factory=list)


#: The columns: a score's field, its heading, and what it is counted out of.
COLUMNS = (
    ("missed_direct", "Direct missed", "direct"),
    ("lowered", "Direct lowered", "direct"),
    ("missed_possible", "Possible missed", "possible"),
    ("false_alarms", "False alarms", None),
    ("false_possible", "False possible", None),
    ("repeated", "Told twice", None),
    ("unmarked", "Not marked", "pairs"),
)


def load_fixture(directory: pathlib.Path = FIXTURE) -> Fixture:
    """Read the stakes, the articles and what each should lead to."""

    def read(name: str) -> Any:
        return json.loads((directory / f"{name}.json").read_text())

    return Fixture(
        stakes=read("stakes")["stakes"],
        articles=read("articles")["articles"],
        events=[
            Event(e["stake"], e["level"], frozenset(e["articles"]))
            for e in read("labels")["events"]
        ],
    )


def judge(
    llm: Any, fixture: Fixture, config: dict[str, Any]
) -> tuple[dict[str, set[str]], list[Any]]:
    """The stakes each article was marked for, and the impacts found.

    Raises:
        RuntimeError: Articles came back unscored or unjudged.
    """
    from dailyscout.models import NewsArticle
    from dailyscout.stakes import resolve_stakes

    articles = [
        NewsArticle(
            title=a["title"],
            link=f"https://eval.invalid/{a['id']}",
            description=a["description"],
            published="",
            source="Evaluation fixture",
            region="Global",
            text=a["text"],
        )
        for a in fixture.articles
    ]
    run_config = {
        **config,
        "stakes": fixture.stakes,
        "min_relevance_score": 0,
        "top_n_stories": len(articles),
    }
    llm.filter_and_categorize(articles, run_config)
    if unscored := sum(1 for a in articles if a.category is None):
        raise RuntimeError(f"the model did not score {unscored} article(s)")
    marked = [a for a in articles if a.stakes]
    stakes, _ = resolve_stakes(run_config)
    results = llm.assess_impact(marked, stakes, [], run_config) if marked else []
    seen = {id(a) for result in results for a in result.articles}
    if unjudged := sum(1 for a in marked if id(a) not in seen):
        raise RuntimeError(f"the model did not judge {unjudged} article(s)")
    marks = {_id(a): set(a.stakes) for a in articles}
    return marks, [r for r in results if r.level != "none"]


def _id(article: Any) -> str:
    name: str = article.link.rsplit("/", 1)[1]
    return name


def score(fixture: Fixture, marks: dict[str, set[str]], impacts: list[Any]) -> Score:
    """Compare what was found with the labels."""
    result = Score()
    told = [
        (i, frozenset(_id(a) for a in i.articles), i.level == "direct" and i.confirmed)
        for i in impacts
    ]
    for event in fixture.events:
        name = f"{'+'.join(sorted(event.articles))} ({event.stake})"
        result.unmarked += [
            f"{a} ({event.stake})"
            for a in sorted(event.articles)
            if event.stake not in marks.get(a, set())
        ]
        own = [
            (i, alarm)
            for i, articles, alarm in told
            if i.stake == event.stake and articles & event.articles
        ]
        if not own:
            missed = (
                result.missed_direct
                if event.level == "direct"
                else result.missed_possible
            )
            missed.append(name)
        elif event.level == "direct" and not any(alarm for _, alarm in own):
            result.lowered.append(name)
        if sum(1 for i, _ in own if i.repeats is None) > 1:
            result.repeated.append(name)
    for impact, articles, alarm in told:
        support = [
            e
            for e in fixture.events
            if e.stake == impact.stake and e.articles & articles
        ]
        name = f"{'+'.join(sorted(articles))} ({impact.stake})"
        if alarm and not any(e.level == "direct" for e in support):
            result.false_alarms.append(name)
        elif not support:
            result.false_possible.append(name)
    return result


def render(results: dict[str, list[Score]], fixture: Fixture) -> str:
    """A table of the mean per run for each model, then what went wrong."""
    totals = {
        "direct": sum(1 for e in fixture.events if e.level == "direct"),
        "possible": sum(1 for e in fixture.events if e.level == "possible"),
        "pairs": sum(len(e.articles) for e in fixture.events),
    }
    headings = [f"{h} (of {totals[of]})" if of else h for _, h, of in COLUMNS]
    lines = [
        "| Model | " + " | ".join(headings) + " |",
        "|---" * (len(COLUMNS) + 1) + "|",
    ]
    for model, scores in results.items():
        means = [
            sum(len(getattr(s, name)) for s in scores) / len(scores)
            for name, _, _ in COLUMNS
        ]
        lines.append(f"| {model} | " + " | ".join(f"{m:.1f}" for m in means) + " |")
    runs = len(next(iter(results.values())))
    lines += [
        "",
        f"Mean of {runs} run(s) over {len(fixture.articles)} invented articles and "
        f"{len(fixture.stakes)} stakes; 0 is best everywhere. A false alarm would have "
        "interrupted the reader.",
    ]
    for model, scores in results.items():
        for name, heading, _ in COLUMNS:
            often = Counter(item for s in scores for item in getattr(s, name))
            if often:
                items = ", ".join(f"{item} ×{n}" for item, n in sorted(often.items()))
                lines += ["", f"{model}, {heading.lower()}: {items}"]
    return "\n".join(lines)


def main(argv: list[str] | None = None, llm: Any = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--config", default=None, help="config file, as for `run`")
    parser.add_argument(
        "--model", action="append", help="a model to measure; may be repeated"
    )
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args(argv)
    if args.runs < 1:
        print("--runs must be at least 1", file=sys.stderr)
        return 2

    try:
        from dailyscout.config import load_config
        from dailyscout.cost import configured_models
        from dailyscout.plugins import create_llm

        config = load_config(args.config)
        fixture = load_fixture()
        if llm is None:
            llm = create_llm(config)
        results: dict[str, list[Score]] = {}
        for model in args.model or [None]:
            chosen = dict(config)
            if model is not None:
                chosen.update(model=model, model_filter=model, model_summarize=model)
            name = model or " + ".join(configured_models(config))
            results[name] = [
                score(fixture, *judge(llm, fixture, chosen)) for _ in range(args.runs)
            ]
    except Exception as exc:  # noqa: BLE001 - one line, not a traceback
        print(f"Evaluation failed: {exc}", file=sys.stderr)
        return 2

    print(render(results, fixture))
    return 0


if __name__ == "__main__":
    sys.exit(main())

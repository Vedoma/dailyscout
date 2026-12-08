# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Measure whether a reader profile makes scoring more relevant (ADR-0021).

Runs the configured provider's real ``filter_and_categorize`` over the invented
articles in ``evals/relevance/``: once with no profile (the baseline) and once
with each profile in ``profiles.json``. Each ranking's top N is checked against
that profile's labels. The target (PRD Objective 3) is met when, for every
profile, precision@N with the profile is higher than the baseline's.

    uv run python scripts/eval_relevance.py [--config config.json] [--top-n 5] [--runs 3]

This calls the model, so it costs money. Each run makes three rankings of 30
articles: with the default ``batch_size`` of 5, that is 18 scoring calls per run.
It prints a Markdown table, then exits 0 when the target is met, 1 when it is
not, and 2 on a usage, configuration or provider error.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from dataclasses import dataclass
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "evals" / "relevance"


@dataclass
class Fixture:
    articles: list[dict[str, str]]
    profiles: dict[str, dict[str, Any]]
    labels: dict[str, set[str]]


def load_fixture(directory: pathlib.Path = FIXTURE) -> Fixture:
    """Read the articles, profiles and labels, dropping ``_comment`` keys."""

    def read(name: str) -> dict[str, Any]:
        data = json.loads((directory / name).read_text())
        return {k: v for k, v in data.items() if not k.startswith("_")}

    return Fixture(
        articles=read("articles.json")["articles"],
        profiles=read("profiles.json"),
        labels={name: set(ids) for name, ids in read("labels.json").items()},
    )


def precision_at(ranked_ids: list[str], relevant: set[str], n: int) -> float:
    """The share of the first *n* ranked ids that are relevant.

    Fewer than *n* results count as misses: a ranking that keeps only two
    articles has not found five relevant ones.
    """
    return len(set(ranked_ids[:n]) & relevant) / n


def rank(llm: Any, fixture: Fixture, config: dict[str, Any], n: int) -> list[str]:
    """Article ids in the order the model's scoring keeps them, at most *n*."""
    from dailyscout.models import NewsArticle

    articles = [
        NewsArticle(
            title=a["title"],
            link=f"https://eval.invalid/{a['id']}",
            description=a["description"],
            published="",
            source="Evaluation fixture",
            region="Global",
        )
        for a in fixture.articles
    ]
    run_config = {**config, "min_relevance_score": 0, "top_n_stories": n}
    kept = llm.filter_and_categorize(articles, run_config)
    return [a.link.rsplit("/", 1)[1] for a in kept]


def evaluate(
    llm: Any, fixture: Fixture, config: dict[str, Any], n: int, runs: int
) -> dict[str, tuple[float, float]]:
    """Mean (baseline, with-profile) precision@N per profile, over *runs*."""
    base = {k: v for k, v in config.items() if k not in ("profile", "user_context")}
    totals = {name: [0.0, 0.0] for name in fixture.profiles}
    for _ in range(runs):
        baseline = rank(llm, fixture, base, n)
        for name, profile in fixture.profiles.items():
            ranked = rank(llm, fixture, {**base, "profile": profile}, n)
            totals[name][0] += precision_at(baseline, fixture.labels[name], n)
            totals[name][1] += precision_at(ranked, fixture.labels[name], n)
    return {name: (b / runs, p / runs) for name, (b, p) in totals.items()}


def target_met(results: dict[str, tuple[float, float]]) -> bool:
    """True when every profile beats the baseline (ADR-0021)."""
    return all(profiled > baseline for baseline, profiled in results.values())


def render(results: dict[str, tuple[float, float]], n: int, runs: int) -> str:
    lines = [
        f"| Profile | Baseline P@{n} | With profile P@{n} | Lift |",
        "|---|---|---|---|",
    ]
    for name, (baseline, profiled) in results.items():
        lines.append(
            f"| {name} | {baseline:.2f} | {profiled:.2f} | {profiled - baseline:+.2f} |"
        )
    verdict = "met" if target_met(results) else "NOT met"
    lines += ["", f"Target {verdict} (mean of {runs} run(s); ADR-0021)."]
    return "\n".join(lines)


def main(argv: list[str] | None = None, llm: Any = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--config", default=None, help="config file, as for `run`")
    parser.add_argument("--top-n", type=int, default=5)
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args(argv)
    if args.top_n < 1 or args.runs < 1:
        print("--top-n and --runs must be at least 1", file=sys.stderr)
        return 2

    try:
        from dailyscout.config import load_config
        from dailyscout.plugins import create_llm

        config = load_config(args.config)
        fixture = load_fixture()
        if llm is None:
            llm = create_llm(config)
        results = evaluate(llm, fixture, config, args.top_n, args.runs)
    except Exception as exc:  # noqa: BLE001 - one line, not a traceback
        print(f"Evaluation failed: {exc}", file=sys.stderr)
        return 2

    print(render(results, args.top_n, args.runs))
    return 0 if target_met(results) else 1


if __name__ == "__main__":
    sys.exit(main())

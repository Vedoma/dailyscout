# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The relevance evaluation harness, without a real model (ADR-0021).

Only the harness is tested here: its metric, its verdict and exit codes, and its
fixture's integrity. Whether a real model meets the target is measured by hand.
"""

import importlib.util
import json
import pathlib
import sys

import pytest

from src.dailyscout.config_schema import validate_profile
from src.dailyscout.llm.base import LLMAdapter

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "eval_relevance", ROOT / "scripts" / "eval_relevance.py"
)
ev = importlib.util.module_from_spec(_spec)
sys.modules["eval_relevance"] = ev  # dataclasses look their module up
_spec.loader.exec_module(ev)


class _KeywordRanker(LLMAdapter):
    """Ranks by overlap with the profile's words; without one, by title length.

    *uses_profile* False ignores the profile, as a model that disregarded it
    would.
    """

    def __init__(self, uses_profile: bool = True) -> None:
        self.uses_profile = uses_profile

    def filter_and_categorize(self, articles, config):
        profile = config.get("profile") if self.uses_profile else None
        words = set()
        if profile:
            for value in profile.values():
                for item in value if isinstance(value, list) else [value]:
                    words |= {w.lower() for w in item.split() if len(w) > 3}

        def score(a):
            text = f"{a.title} {a.description}".lower()
            return sum(w in text for w in words) if words else len(a.title)

        ranked = sorted(articles, key=score, reverse=True)
        return ranked[: config["top_n_stories"]]

    def generate_summaries(self, articles, config):
        return articles


@pytest.fixture(scope="module")
def fixture():
    return ev.load_fixture()


class TestFixture:
    def test_thirty_articles_with_unique_ids(self, fixture):
        ids = [a["id"] for a in fixture.articles]
        assert len(ids) == 30 and len(set(ids)) == 30

    def test_every_label_names_an_article(self, fixture):
        ids = {a["id"] for a in fixture.articles}
        for name, labelled in fixture.labels.items():
            assert labelled <= ids, name

    def test_every_profile_is_labelled_and_valid_configuration(self, fixture):
        assert set(fixture.profiles) == set(fixture.labels)
        for profile in fixture.profiles.values():
            assert validate_profile(profile) == []

    def test_each_profile_has_more_relevant_articles_than_n(self, fixture):
        for labelled in fixture.labels.values():
            assert len(labelled) >= 5


class TestMetric:
    def test_precision_counts_relevant_in_the_top_n(self):
        assert ev.precision_at(["a", "b", "c", "d"], {"a", "c", "z"}, 4) == 0.5

    def test_a_short_ranking_counts_its_gaps_as_misses(self):
        assert ev.precision_at(["a"], {"a"}, 5) == 0.2

    def test_only_the_top_n_count(self):
        assert ev.precision_at(["x", "a"], {"a"}, 1) == 0.0

    def test_the_target_needs_every_profile_to_beat_the_baseline(self):
        assert ev.target_met({"p": (0.2, 0.6), "q": (0.4, 0.8)})
        assert not ev.target_met({"p": (0.2, 0.6), "q": (0.4, 0.4)})


class TestHarness:
    def test_a_profile_aware_ranker_meets_the_target(self, fixture):
        results = ev.evaluate(_KeywordRanker(), fixture, {}, n=5, runs=1)
        assert ev.target_met(results), results

    def test_a_ranker_that_ignores_the_profile_does_not(self, fixture):
        results = ev.evaluate(_KeywordRanker(False), fixture, {}, n=5, runs=2)
        assert not ev.target_met(results)
        assert all(b == p for b, p in results.values())

    def test_the_baseline_drops_any_configured_profile(self, fixture):
        config = {"profile": fixture.profiles["fintech"], "user_context": {"x": 1}}
        seen = []

        class _Spy(_KeywordRanker):
            def filter_and_categorize(self, articles, config):
                seen.append(config.get("profile"))
                return super().filter_and_categorize(articles, config)

        ev.evaluate(_Spy(), fixture, config, n=5, runs=1)
        assert seen[0] is None  # the baseline ranking
        assert seen[1:] == list(fixture.profiles.values())


class TestMain:
    def _config(self, tmp_path) -> str:
        path = tmp_path / "config.json"
        path.write_text(json.dumps({}))
        return str(path)

    def test_exit_0_and_a_table_when_met(self, tmp_path, capsys):
        code = ev.main(
            ["--config", self._config(tmp_path), "--runs", "1"], llm=_KeywordRanker()
        )
        out = capsys.readouterr().out
        assert code == 0
        assert "| Profile | Baseline P@5 | With profile P@5 | Lift |" in out
        assert "Target met" in out

    def test_exit_1_when_not_met(self, tmp_path, capsys):
        code = ev.main(
            ["--config", self._config(tmp_path), "--runs", "1"],
            llm=_KeywordRanker(False),
        )
        assert code == 1 and "Target NOT met" in capsys.readouterr().out

    def test_exit_2_on_bad_arguments_or_errors(self, tmp_path, capsys):
        assert ev.main(["--top-n", "0"], llm=_KeywordRanker()) == 2
        missing = str(tmp_path / "nope.json")
        assert ev.main(["--config", missing], llm=_KeywordRanker()) == 2
        assert "Evaluation failed" in capsys.readouterr().err

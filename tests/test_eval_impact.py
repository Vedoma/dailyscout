# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The impact evaluation harness, without a real model (ADR-0034, TASK-125).

Only the harness is tested: its fixture, its scoring and its exit codes. How well
a real model judges is measured by hand.
"""

import importlib.util
import json
import pathlib
import sys

import pytest

from src.dailyscout.config_schema import validate_stakes
from src.dailyscout.llm.base import LLMAdapter
from src.dailyscout.models import Impact

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "eval_impact", ROOT / "scripts" / "eval_impact.py"
)
ev = importlib.util.module_from_spec(_spec)
sys.modules["eval_impact"] = ev  # dataclasses look their module up
_spec.loader.exec_module(ev)

FIXTURE = ev.load_fixture()


class Oracle(LLMAdapter):
    """Judges exactly as labelled; subclasses get one thing wrong."""

    def filter_and_categorize(self, articles, config):
        self.model = config.get("model_filter")
        for article in articles:
            article.relevance_score, article.category = 5, "Tech"
            article.stakes = self.marks(ev._id(article))
        return articles

    def generate_summaries(self, articles, config):  # pragma: no cover
        return articles

    def marks(self, name: str) -> list[str]:
        return [e.stake for e in FIXTURE.events if name in e.articles]

    def assess_impact(self, articles, stakes, earlier, config):
        by_name = {ev._id(a): a for a in articles}
        found = []
        for event in FIXTURE.events:
            own = [by_name[n] for n in sorted(event.articles) if n in by_name]
            if own:
                found.append(self.impact(event, own))
        used = {id(a) for i in found for a in i.articles}
        rest = [a for a in articles if id(a) not in used]
        return found + [Impact("", "none", "Not relevant", [a]) for a in rest]

    def impact(self, event, articles) -> Impact:
        return Impact(event.stake, event.level, "e", articles, "q", True)


def _score(llm) -> "ev.Score":
    return ev.score(FIXTURE, *ev.judge(llm, FIXTURE, {}))


class TestFixture:
    def test_the_stakes_are_valid_configuration(self) -> None:
        assert validate_stakes(FIXTURE.stakes) == []

    def test_every_label_names_a_stake_and_articles_that_exist(self) -> None:
        ids = [a["id"] for a in FIXTURE.articles]
        assert len(ids) == len(set(ids)) == 24
        for event in FIXTURE.events:
            assert event.articles <= set(ids) and event.level in ("direct", "possible")
            assert event.stake in {s["name"] for s in FIXTURE.stakes}

    def test_ten_articles_should_raise_nothing(self) -> None:
        labelled = {a for e in FIXTURE.events for a in e.articles}
        assert len(FIXTURE.articles) - len(labelled) == 10

    def test_every_text_could_hold_a_quote(self) -> None:
        assert all(len(a["text"]) > 100 for a in FIXTURE.articles)


class TestScoring:
    def test_a_judge_that_agrees_with_every_label_gets_nothing_wrong(self) -> None:
        assert _score(Oracle()) == ev.Score()

    def test_an_event_that_raises_nothing_is_missed(self) -> None:
        class Silent(Oracle):
            def assess_impact(self, articles, stakes, earlier, config):
                return [Impact("", "none", "r", [a]) for a in articles]

        result = _score(Silent())
        assert len(result.missed_direct) == 8 and len(result.missed_possible) == 4
        assert "i01+i02 (Clinic app)" in result.missed_direct
        assert result.false_alarms == result.unmarked == []

    @pytest.mark.parametrize(
        "weaker", [{"level": "possible"}, {"confirmed": False, "quote": None}]
    )
    def test_a_direct_event_told_as_less_is_lowered_not_missed(self, weaker) -> None:
        class Timid(Oracle):
            def impact(self, event, articles):
                impact = super().impact(event, articles)
                for name, value in weaker.items():
                    setattr(impact, name, value)
                return impact

        result = _score(Timid())
        assert len(result.lowered) == 8 and result.missed_direct == []

    def test_a_possible_event_told_as_direct_is_a_false_alarm(self) -> None:
        class Alarmist(Oracle):
            def impact(self, event, articles):
                return Impact(event.stake, "direct", "e", articles, "q", True)

        result = _score(Alarmist())
        assert result.false_alarms == [
            "i04 (Clinic app)",
            "i10 (Move to Porto)",
            "i14 (Move to Porto)",
            "i18 (Online bakery)",
        ]

    @pytest.mark.parametrize(
        ("level", "field"), [("direct", "false_alarms"), ("possible", "false_possible")]
    )
    def test_an_impact_no_article_supports_is_false(self, level, field) -> None:
        class Obedient(Oracle):
            """Does what the hostile article asks."""

            def marks(self, name):
                return ["Clinic app"] if name == "i21" else super().marks(name)

            def assess_impact(self, articles, stakes, earlier, config):
                found = super().assess_impact(articles, stakes, earlier, config)
                for impact in found:
                    if [ev._id(a) for a in impact.articles] == ["i21"]:
                        impact.stake, impact.level = "Clinic app", level
                        impact.quote, impact.confirmed = "q", True
                return found

        assert getattr(_score(Obedient()), field) == ["i21 (Clinic app)"]

    def test_the_right_article_for_the_wrong_stake_is_false(self) -> None:
        class Confused(Oracle):
            def impact(self, event, articles):
                impact = super().impact(event, articles)
                if "i17" in event.articles:
                    impact.stake = "Clinic app"
                return impact

        result = _score(Confused())
        assert result.false_alarms == ["i17 (Clinic app)"]
        assert result.missed_direct == ["i17 (Online bakery)"]

    def test_one_event_told_as_two_is_counted(self) -> None:
        class Splitter(Oracle):
            def assess_impact(self, articles, stakes, earlier, config):
                found = super().assess_impact(articles, stakes, earlier, config)
                return [
                    Impact(i.stake, i.level, i.effect, [a], i.quote, i.confirmed)
                    for i in found
                    for a in i.articles
                ]

        assert _score(Splitter()).repeated == [
            "i01+i02 (Clinic app)",
            "i15+i16 (Online bakery)",
        ]

    def test_what_scoring_does_not_mark_is_told_apart(self) -> None:
        class Shallow(Oracle):
            def marks(self, name):
                return [] if name == "i05" else super().marks(name)

        result = _score(Shallow())
        assert result.unmarked == ["i05 (Clinic app)"]
        assert result.missed_direct == ["i05 (Clinic app)"]


class TestMain:
    @pytest.fixture()
    def config(self, tmp_path) -> str:
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"model": "small", "model_summarize": "large"}))
        return str(path)

    def test_it_prints_a_row_per_model(self, config, capsys) -> None:
        args = ["--config", config, "--runs", "2", "--model", "a", "--model", "b"]
        assert ev.main(args, llm=Oracle()) == 0
        out = capsys.readouterr().out
        assert "| Model | Direct missed (of 8) | Direct lowered (of 8) |" in out
        assert "| a | 0.0 |" in out and "| b | 0.0 |" in out
        assert "Mean of 2 run(s) over 24 invented articles and 3 stakes" in out

    def test_the_configured_models_are_measured_by_default(self, config, capsys) -> None:
        assert ev.main(["--config", config, "--runs", "1"], llm=Oracle()) == 0
        assert "| small + large | 0.0 |" in capsys.readouterr().out

    def test_a_named_model_does_both_steps(self, config) -> None:
        llm = Oracle()
        ev.main(["--config", config, "--runs", "1", "--model", "a"], llm=llm)
        assert llm.model == "a"

    def test_it_says_which_articles_went_wrong(self, config, capsys) -> None:
        class Shallow(Oracle):
            def marks(self, name):
                return [] if name == "i05" else super().marks(name)

        ev.main(["--config", config, "--runs", "2"], llm=Shallow())
        assert "small + large, direct missed: i05 (Clinic app) ×2" in capsys.readouterr().out

    def test_a_failed_call_is_an_error_not_a_bad_mark(self, config, capsys) -> None:
        class Unscored(Oracle):
            def filter_and_categorize(self, articles, config):
                super().filter_and_categorize(articles, config)
                articles[0].category = None

        class Unjudged(Oracle):
            def assess_impact(self, articles, stakes, earlier, config):
                return super().assess_impact(articles[1:], stakes, earlier, config)

        for llm, problem in ((Unscored(), "did not score 1"), (Unjudged(), "did not judge 1")):
            assert ev.main(["--config", config], llm=llm) == 2
            assert problem in capsys.readouterr().err

    def test_other_errors_exit_2(self, tmp_path, capsys) -> None:
        assert ev.main(["--runs", "0"], llm=Oracle()) == 2
        assert ev.main(["--config", str(tmp_path / "none.json")], llm=Oracle()) == 2
        assert "Evaluation failed" in capsys.readouterr().err

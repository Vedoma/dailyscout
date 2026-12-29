# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""An article is not scored twice (ADR-0035, TASK-119, @AC-alert-9)."""

import sqlite3
from collections import Counter
from datetime import timedelta
from unittest.mock import patch

import pytest

from src.dailyscout.scored import fingerprint
from src.dailyscout.store.base import ArticleStore, StoreError
from src.dailyscout.store.sqlite import SQLiteArticleStore
from tests.test_impact_run import CLINIC, FakeLLM, Harness, _article, _direct
from tests.test_once_daily import Hourly, at

PROFILE = {"role": "Head of product", "interests": ["payments"]}


def _scored(h: Harness) -> list[str]:
    return [a.title for a in h.llm.scored]


def _dull(n: int, **over):
    return _article(n, score=1, marks=(), **over)


@pytest.fixture()
def h(tmp_path) -> Harness:
    return Harness(tmp_path)


class TestWhatIsRemembered:
    def test_an_irrelevant_article_is_scored_by_one_run_only(self, h, caplog) -> None:
        """@AC-alert-9"""
        caplog.set_level("INFO")
        h.run([_dull(1), _article(2, marks=(), category="Skip")])
        assert _scored(h) == ["Story 1", "Story 2"]
        h.run([_dull(1), _article(2, marks=(), category="Skip"), _dull(3)])
        assert _scored(h) == ["Story 3"]
        assert "Skipping 2 article(s) already scored as irrelevant" in caplog.text

    def test_one_the_model_did_not_score_is_not(self, h) -> None:
        h.run([_dull(1, category=None)])
        h.run([_dull(1)])
        assert _scored(h) == ["Story 1"]

    def test_a_relevant_one_without_room_in_the_digest_is_not(self, h) -> None:
        news = [_article(n, score=9 - n, marks=()) for n in (1, 2)]
        h.run(news, top_n_stories=1)
        h.run(news, top_n_stories=1)
        assert _scored(h) == ["Story 2"]

    def test_a_marked_one_is_once_it_has_been_judged(self, h) -> None:
        news = [_article(1, score=1)]
        set_aside = lambda arts: [_direct(arts[0], level="none")]  # noqa: E731
        h.run(news, set_aside)
        h.run(news, set_aside)
        assert (_scored(h), h.llm.sent) == ([], [])

    def test_a_marked_one_not_judged_yet_is_scored_again(self, h) -> None:
        """Over the run's limit, it would otherwise never be judged."""
        news = [_article(n, score=5 - n) for n in (1, 2)]
        aside = lambda arts: [_direct(a, level="none") for a in arts]  # noqa: E731
        h.run(news, aside, impact_max_per_run=1)
        h.run(news, aside, impact_max_per_run=1)
        assert _scored(h) == ["Story 2"]
        assert [[a.title for a in batch] for batch in h.llm.sent] == [["Story 2"]]

    def test_one_that_could_not_be_judged_is_still_tried_again(self, h) -> None:
        news = [_article(1, score=1)]
        h.run(news, lambda arts: [])
        h.run(news)
        assert [[a.title for a in batch] for batch in h.llm.sent] == [["Story 1"]]
        assert [i.effect for i in h.impacts()] == ["By Story 1"]

    def test_a_dry_run_remembers_nothing(self, h) -> None:
        h.run([_dull(1)], dry_run=True)
        h.run([_dull(1)])
        assert _scored(h) == ["Story 1"]


class TestWhatItWasJudgedBy:
    @pytest.mark.parametrize(
        "change",
        [
            {"profile": {**PROFILE, "interests": ["payments", "robots"]}},
            {"stakes": [{**CLINIC, "about": "Telemedicine for vets"}]},
            {"stakes": [{**CLINIC, "changes_if": ["a new duty"]}]},
            {"model_filter": "another"},
            {"model": "another"},
            {"min_relevance_score": 3},
        ],
    )
    def test_a_change_scores_everything_afresh(self, h, change) -> None:
        h.config |= {"profile": PROFILE, "model": "one"}
        h.run([_dull(1)])
        h.run([_dull(1)], **change)
        assert _scored(h) == ["Story 1"]

    def test_a_setting_that_decides_nothing_does_not(self, h) -> None:
        h.run([_dull(1)], model_filter="m")
        h.run([_dull(1)], model_filter="m", model_summarize="other", batch_size=1)
        assert _scored(h) == []

    def test_neither_the_profile_nor_a_stake_is_stored(self, h) -> None:
        """Do not store them in the fingerprint."""
        h.run([_dull(1)], profile=PROFILE)
        with sqlite3.connect(h.path) as connection:
            [(link, kept)] = connection.execute(
                "SELECT link, fingerprint FROM scored_links"
            ).fetchall()
        assert link == "https://ex.com/1"
        assert len(kept) == 64 and set(kept) <= set("0123456789abcdef")
        assert kept == fingerprint({**h.config, "profile": PROFILE})


class TestWhenItApplies:
    def test_a_daily_run_without_stakes_works_as_before(self, h) -> None:
        for _ in range(2):
            h.run([_dull(1)], stakes=[])
            assert _scored(h) == ["Story 1"]

    def test_once_daily_without_stakes_remembers_too(self, h) -> None:
        for expected in (["Story 1"], []):
            h.run([_dull(1)], stakes=[], delivery_schedule="once-daily")
            assert _scored(h) == expected

    def test_a_store_that_cannot_remember_scores_again(self, h) -> None:
        class Forgetful(SQLiteArticleStore):
            remember_scored = ArticleStore.remember_scored
            scored_links = ArticleStore.scored_links

        for _ in range(2):
            h.run([_dull(1)], store=Forgetful(h.path))
            assert "Story 1" in _scored(h)

    def test_failing_to_remember_does_not_fail_the_run(self, h, caplog) -> None:
        store = SQLiteArticleStore(h.path)
        with patch.object(store, "remember_scored", side_effect=StoreError("full")):
            assert h.run([_dull(1), _article(2, marks=())], store=store) == 0
        assert "full" in caplog.text


def test_a_day_of_hourly_runs_scores_each_article_once(tmp_path) -> None:
    """The enforcement ADR-0035 asks for, with every kind of article."""
    h = Hourly(tmp_path)
    h.read("record_empty_delivery", at("2026-12-29T07:00:00"))
    kinds = [
        lambda n: _article(n, marks=()),  # collected
        _dull,  # irrelevant
        lambda n: _article(n),  # sent as an alert
        lambda n: _article(n, score=1),  # below the threshold, sent as an alert
        lambda n: _article(n, score=2, title=f"Aside {n}"),  # judged, set aside
    ]

    def judge(arts):
        return [_direct(a, level="none" if "Aside" in a.title else "direct") for a in arts]

    scored: Counter[str] = Counter()
    for hour in range(24):
        fetched = [kinds[n % 5](n) for n in range(hour + 1)]
        llm = FakeLLM(judge)
        moment = at("2026-12-29T08:05:00") + timedelta(hours=hour)
        assert h.run_at(moment, fetched, llm=llm, alerts={"max_per_day": 20}) == 0
        scored.update(a.title for a in llm.scored)
    assert len(scored) == 24 and set(scored.values()) == {1}
    assert sum(1 for s in h.sent if s[1] == "Daily Scout digest") == 1

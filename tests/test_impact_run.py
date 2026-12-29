# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Impacts in a run: judged, recorded and tried again (ADR-0034, TASK-114).

Derived from docs/spec/behavior/impact.feature. Each test drives main() with a
real SQLite store and a stand-in source, model and delivery.
"""

import logging
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.impact import NOT_JUDGED, ImpactWatch
from src.dailyscout.llm.base import LLMAdapter
from src.dailyscout.models import Impact, ImpactCheck, NewsArticle
from src.dailyscout.store.base import ArticleStore, StoreError
from src.dailyscout.store.sqlite import SQLiteArticleStore

CLINIC = {"name": "Clinic app", "about": "Telemedicine", "depends_on": ["Device rules"]}
ALWAYS = (
    datetime(2000, 1, 1, tzinfo=timezone.utc),
    datetime(2999, 1, 1, tzinfo=timezone.utc),
)


def _article(n: int, score: int = 7, marks=("Clinic app",), **over) -> NewsArticle:
    values = {
        "title": f"Story {n}",
        "link": f"https://ex.com/{n}",
        "description": f"Snippet {n}",
        "published": "",
        "source": "Wire",
        "region": "",
        "relevance_score": score,
        "category": "Tech",
        "stakes": list(marks),
    }
    return NewsArticle(**{**values, **over})


class FakeLLM(LLMAdapter):
    """Scores by the article's own score; judges with a function the test gives."""

    def __init__(self, judge=None) -> None:
        self.sent: list[list[NewsArticle]] = []
        self.earlier: list[list[Impact]] = []
        self.scored: list[NewsArticle] = []
        self._judge = judge or (lambda articles: [_direct(a) for a in articles])

    def filter_and_categorize(self, articles, config):
        self.scored += articles
        self._record_usage("m", 1, 1)
        passed = [
            a for a in articles if a.relevance_score >= 5 and a.category != "Skip"
        ]
        return sorted(passed, key=lambda a: -a.relevance_score)[
            : config["top_n_stories"]
        ]

    def generate_summaries(self, articles, config):
        for article in articles:
            article.summary = f"Summary of {article.title}"
        return articles

    def assess_impact(self, articles, stakes, earlier, config):
        self.sent.append(list(articles))
        self.earlier.append(list(earlier))
        self._record_usage("judge", 1, 1)
        return self._judge(articles)


def _direct(article, level="direct", **over) -> Impact:
    values = {"quote": "q", "confirmed": True, **over}
    return Impact("Clinic app", level, f"By {article.title}", [article], **values)


class Harness:
    def __init__(self, tmp_path) -> None:
        self.path = str(tmp_path / "s.db")
        self.config = {"store_path": self.path, "top_n_stories": 10, "stakes": [CLINIC]}

    def run(
        self,
        articles,
        judge=None,
        dry_run=False,
        llm=None,
        store=None,
        delivery=None,
        alerts_to=None,
        source=None,
        **config,
    ) -> int:
        """One run. *alerts_to* receives what goes to another platform."""
        self.llm = llm or FakeLLM(judge)
        if delivery is None:
            delivery = MagicMock()
            delivery.deliver.return_value = True
        self.delivery = delivery
        merged = {**self.config, **config}
        digest = merged.get("delivery_platform", "slack")

        def create(wanted):
            same = wanted.get("delivery_platform", "slack") == digest
            return self.delivery if same else alerts_to

        if source is None:
            source = MagicMock()
            source.fetch.return_value = list(articles)
        self.source = source
        module = "src.dailyscout.pipeline"
        with (
            patch(f"{module}.load_config", return_value=merged),
            patch(f"{module}.create_source", return_value=self.source),
            patch(f"{module}.create_llm", return_value=self.llm),
            patch(f"{module}.create_delivery", side_effect=create),
            patch(
                f"{module}.create_store",
                return_value=store or SQLiteArticleStore(self.path),
            ),
        ):
            from src.dailyscout.pipeline import main

            return main(dry_run=dry_run)

    @property
    def briefing(self):
        """What the last run's digest said."""
        [briefing] = self.delivery.format_briefing.call_args.args
        return briefing

    def read(self, method: str, *args):
        store = SQLiteArticleStore(self.path)
        store.open({})
        try:
            return getattr(store, method)(*args)
        finally:
            store.close()

    def impacts(self) -> list[Impact]:
        return self.read("impacts_between", *ALWAYS)

    def outcomes(self) -> dict[str, str]:
        kinds = ("impact", "aside", "pending")
        return {
            c.link: k for k in kinds for c in self.read("checks_between", *ALWAYS, k)
        }


@pytest.fixture()
def h(tmp_path) -> Harness:
    return Harness(tmp_path)


class TestJudging:
    def test_a_marked_article_is_judged_and_its_impact_recorded(self, h) -> None:
        """@AC-impact-1, as far as the store"""
        assert h.run([_article(1), _article(2, marks=())]) == 0
        [impact] = h.impacts()
        assert (impact.stake, impact.level, impact.quote) == (
            "Clinic app",
            "direct",
            "q",
        )
        assert [a.link for a in impact.articles] == ["https://ex.com/1"]
        assert [[a.link for a in batch] for batch in h.llm.sent] == [
            ["https://ex.com/1"]
        ]

    def test_an_article_below_the_threshold_is_judged(self, h) -> None:
        """@AC-impact-2"""
        assert h.run([_article(1, score=1), _article(2, marks=())]) == 0
        assert [a.link for a in h.impacts()[0].articles] == ["https://ex.com/1"]
        assert [a.title for a in h.briefing.articles] == ["Story 2"]

    def test_it_is_judged_even_when_nothing_is_relevant(self, h) -> None:
        assert h.run([_article(1, score=1)]) == 0
        assert len(h.impacts()) == 1

    def test_a_near_miss_keeps_its_reason(self, h) -> None:
        h.run([_article(1)], lambda arts: [Impact("", "none", "Other country.", arts)])
        [check] = h.read("checks_between", *ALWAYS, "aside")
        assert check.reason == "Other country." and check.stakes == ["Clinic app"]
        assert h.impacts() == []

    def test_the_best_scored_are_judged_up_to_the_limit(self, h, caplog) -> None:
        articles = [_article(n, score=n) for n in range(1, 6)]
        h.run(articles, impact_max_per_run=2)
        assert [a.relevance_score for a in h.llm.sent[0]] == [5, 4]
        assert "3 marked article(s) were over impact_max_per_run" in caplog.text
        assert len(h.outcomes()) == 2

    def test_a_judged_article_is_not_judged_again(self, h) -> None:
        h.run([_article(1, score=1)])
        h.run([_article(1, score=1), _article(2, score=1)])
        assert [a.link for a in h.llm.sent[0]] == ["https://ex.com/2"]

    def test_a_weekly_run_judges_too(self, h) -> None:
        assert h.run([_article(1, score=1)], delivery_schedule="weekly") == 0
        assert len(h.impacts()) == 1

    def test_usage_of_both_steps_is_logged_once(self, h, caplog) -> None:
        with caplog.at_level("INFO"):
            h.run([_article(1)])
        assert caplog.text.count("LLM usage: m") == 1
        assert caplog.text.count("LLM usage: judge") == 1


class TestEarlier:
    def test_recorded_impacts_are_shown_and_a_repeat_is_not_new(self, h) -> None:
        """@AC-impact-6"""
        h.run([_article(1)])
        [first] = h.impacts()
        h.run([_article(2)], lambda arts: [_direct(arts[0], repeats=first.id)])
        assert [i.id for i in h.llm.earlier[0]] == [first.id]
        assert h.impacts()[0].repeats == first.id
        assert h.read("untold_impacts") == []
        # The repeat is not shown to the model beside the event it repeats.
        h.run([_article(3)])
        assert [i.id for i in h.llm.earlier[0]] == [first.id]

    def test_old_ones_and_other_stakes_are_not_shown(self, h) -> None:
        now = datetime.now(timezone.utc)
        for stake, days in (("Clinic app", 31), ("Removed", 1), ("clinic APP", 2)):
            impact = Impact(stake, "direct", "e", [_article(9)])
            h.read("record_impacts", [impact], [], now - timedelta(days=days))
        h.run([_article(1)])
        assert [i.stake for i in h.llm.earlier[0]] == ["clinic APP"]


class TestNotJudged:
    """@AC-impact-11"""

    @pytest.mark.parametrize("next_articles", [[], [_article(2, marks=())]])
    def test_an_article_left_out_is_judged_by_the_next_run(
        self, h, next_articles, caplog
    ) -> None:
        full = _article(1, score=1, text="Whole text")
        h.run([full, _article(3)], lambda arts: [])
        assert set(h.outcomes().values()) == {"pending"}
        assert "2 article(s) could not be judged" in caplog.text
        h.run(next_articles)
        assert sorted(a.link for a in h.llm.sent[0]) == [
            "https://ex.com/1",
            "https://ex.com/3",
        ]
        assert "Whole text" in [a.text for a in h.llm.sent[0]]
        assert set(h.outcomes().values()) == {"impact"}

    def test_an_error_while_judging_never_costs_the_digest(self, h, caplog) -> None:
        def broken(articles):
            raise RuntimeError("provider down")

        assert h.run([_article(1)], broken) == 1  # but the run says so
        h.delivery.deliver.assert_called_once()
        assert h.outcomes() == {"https://ex.com/1": "pending"}
        assert "left for the next run" in caplog.text

    def test_what_waits_goes_before_better_scored_news(self, h) -> None:
        h.run([_article(1, score=1)], lambda arts: [])
        h.run([_article(2, score=9)], impact_max_per_run=1)
        assert [a.link for a in h.llm.sent[0]] == ["https://ex.com/1"]

    def test_trying_again_ends_with_a_reason(self, h) -> None:
        article = _article(1)
        for days in (4, 2):  # the second failure does not restart the clock
            at = datetime.now(timezone.utc) - timedelta(days=days)
            waiting = ImpactCheck(
                article.link, ["Clinic app"], "pending", article=article
            )
            h.read("record_impacts", [], [waiting], at)
        h.run([], lambda arts: [])
        [check] = h.read("checks_between", *ALWAYS, "aside")
        assert check.reason == NOT_JUDGED
        h.run([])
        assert h.llm.sent == []

    def test_one_waiting_for_a_removed_stake_is_left_alone(self, h) -> None:
        h.run([_article(1)], lambda arts: [])
        h.run([], stakes=[{"name": "Other", "about": "x"}])
        assert h.llm.sent == []


class TestText:
    def test_a_page_is_read_once_for_judging_and_summarising(self, h) -> None:
        both, digest_only = _article(1, score=9), _article(2, score=8, marks=())
        with patch("src.dailyscout.article_text.ArticleTextFetcher") as fetcher:
            fetcher.return_value.text.return_value = None  # a page that cannot be read
            with patch("src.dailyscout.pipeline.missing_extra", return_value=None):
                h.run([both, digest_only], fetch_article_text=True)
        asked = [call.args[0] for call in fetcher.return_value.text.call_args_list]
        assert asked == [both.link, digest_only.link]


class TestRefusal:
    def test_an_adapter_that_cannot_judge_is_refused_by_name(self, h, caplog) -> None:
        class OldLLM(LLMAdapter):
            def filter_and_categorize(self, articles, config):
                return articles

            def generate_summaries(self, articles, config):
                return articles

        assert h.run([_article(1)], llm=OldLLM()) == 1
        h.source.fetch.assert_not_called()
        assert "OldLLM cannot judge impact" in caplog.text

    def test_a_store_that_cannot_keep_impacts_is_refused_by_name(
        self, h, caplog
    ) -> None:
        class OldStore(ArticleStore):
            def open(self, config): ...
            def has_delivered(self, link): ...
            def record_delivery(self, articles): ...
            def delivered_between(self, start, end): ...
            def prune(self, older_than): ...
            def close(self): ...

        assert h.run([_article(1)], store=OldStore()) == 1
        h.source.fetch.assert_not_called()
        assert "OldStore cannot keep impacts" in caplog.text


def test_impacts_that_cannot_be_recorded_fail_the_run_after_the_digest(
    h, caplog
) -> None:
    store = SQLiteArticleStore(h.path)
    with patch.object(store, "record_impacts", side_effect=StoreError("disk full")):
        assert h.run([_article(1)], store=store) == 1
    h.delivery.deliver.assert_called_once()
    assert "disk full" in caplog.text


@pytest.mark.parametrize("schedule", ["daily", "weekly"])
def test_a_dry_run_prints_impacts_and_records_nothing(h, capsys, schedule) -> None:
    def judge(articles):
        return [
            _direct(articles[0]),
            _direct(articles[1], level="possible", confirmed=False),
        ]

    articles = [_article(1, score=9), _article(2)]
    assert h.run(articles, judge, dry_run=True, delivery_schedule=schedule) == 0
    out = capsys.readouterr().out
    assert "[dry-run] 2 impact(s) on your stakes:" in out
    assert "  [direct] Clinic app: By Story 1" in out
    assert "  [possible, unconfirmed] Clinic app: By Story 2" in out
    assert h.impacts() == [] and h.outcomes() == {}


def test_a_dry_run_says_what_it_could_not_judge(h, capsys) -> None:
    articles = [_article(n) for n in range(1, 4)]
    h.run(articles, lambda arts: [], dry_run=True, impact_max_per_run=2)
    out = capsys.readouterr().out
    assert "0 impact(s) on your stakes:\n  3 marked article(s) were not judged." in out


@pytest.mark.parametrize("stakes, shown", [([CLINIC], False), ([], True)])
def test_a_providers_debug_log_never_shows_the_prompt(h, caplog, stakes, shown) -> None:
    """Provider SDKs log whole requests at DEBUG, which --verbose turns on."""

    class ChattyLLM(FakeLLM):
        def filter_and_categorize(self, articles, config):
            logging.getLogger("some_sdk").debug("request: PROMPT")
            logging.getLogger("some_sdk").info("sent")
            return super().filter_and_categorize(articles, config)

    root, ours = logging.getLogger(), logging.getLogger("src.dailyscout")
    before = root.level, ours.level
    try:
        root.setLevel(logging.DEBUG)
        h.run([_article(1)], llm=ChattyLLM(), stakes=stakes)
        assert ("PROMPT" in caplog.text) is shown
        assert "sent" in caplog.text
    finally:
        root.setLevel(before[0])
        ours.setLevel(before[1])


class TestWithoutStakes:
    """@AC-impact-9"""

    @pytest.mark.parametrize("stakes", [[], [{**CLINIC, "until": "2020-01-01"}]])
    def test_nothing_is_judged_read_or_written(self, h, stakes) -> None:
        store = SQLiteArticleStore(h.path)
        with patch.object(store, "pending_checks", side_effect=AssertionError("read")):
            assert h.run([_article(1)], stakes=stakes, store=store) == 0
        assert h.llm.sent == [] and h.outcomes() == {}

    def test_an_old_adapter_and_store_are_not_refused(self, h) -> None:
        assert ImpactWatch.of({}, object(), object()) is None

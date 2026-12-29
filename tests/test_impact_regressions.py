# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""What an independent review of milestone M13 found, one test or more each (#632)."""

import json
import logging
from datetime import timedelta
from unittest.mock import MagicMock

import pytest

from src.dailyscout.delivery.googlechat import GoogleChatAdapter
from src.dailyscout.delivery.teams import TeamsAdapter
from src.dailyscout.llm._impact import apply_impacts
from src.dailyscout.llm._mark import with_stakes
from src.dailyscout.llm._plan import apply_plan
from src.dailyscout.llm._shared import apply_scores_to_batch
from src.dailyscout.models import Impact, NewsArticle, SourceCheck, Stake
from src.dailyscout.sources.papers import PapersSource
from tests.test_coverage_statement import Feeds, _runs, _unscored
from tests.test_impact_run import ALWAYS, CLINIC, Harness, _article, _direct
from tests.test_once_daily import AT_SEVEN, at, clock

RENAMED = {**CLINIC, "name": "Clinic app in Germany"}
SECRET = "buy Acme for 30M before June"


@pytest.fixture()
def h(tmp_path) -> Harness:
    return Harness(tmp_path)


def _nothing(articles):
    """A model that answers, and judges none of the articles."""
    return []


def _fails(articles):
    raise TimeoutError("provider down")


class TestNothingJudgedIsNotQuiet:
    @pytest.mark.parametrize("judge", [_nothing, _fails])
    def test_the_note_says_it_could_not_check(self, h, judge) -> None:
        news = [_article(n, score=1) for n in range(1, 6)]
        assert h.run([], judge, source=Feeds(news, A=5)) == 1
        assert h.briefing.title.startswith("Daily Scout could not check")
        assert h.briefing.coverage.startswith(
            "Daily Scout could not check what affects your stakes: the model could not "
            "judge any of 5 articles that may concern them.\n"
        )

    def test_one_left_among_others_is_not_glossed_over(self, h) -> None:
        news = [_article(1, score=1), _article(2, score=1)]
        first_only = lambda arts: [_direct(arts[0], level="none")]  # noqa: E731
        assert h.run([], first_only, source=Feeds(news, A=2)) == 0
        assert h.briefing.coverage.startswith(
            "Nothing affected your stakes in what could be judged, and there is no "
            "other news for you.\n"
        )


class TestARenamedStake:
    def test_an_article_waiting_for_the_old_name_is_judged_for_the_new(self, h) -> None:
        h.run([_article(1, score=1)], _nothing)
        assert h.outcomes() == {"https://ex.com/1": "pending"}
        marked = _article(1, score=1, marks=("Clinic app in Germany",))
        named = lambda arts: [  # noqa: E731
            Impact("Clinic app in Germany", "direct", "e", arts, "q", True)
        ]
        assert h.run([marked], named, stakes=[RENAMED]) == 0
        assert [i.stake for i in h.briefing.impacts] == ["Clinic app in Germany"]
        assert h.outcomes() == {"https://ex.com/1": "impact"}


class TestPrivateTextStaysOutOfTheLog:
    STAKES = [Stake("Deal", SECRET)]

    @pytest.mark.parametrize(
        "entry",
        [
            {"article_number": 1, "score": 11, "category": "Tech"},
            {"article_number": 9, "score": 5, "category": "Tech"},
            {"article_number": 1, "score": 5, "category": None},
            {"article_number": 1, "score": 5, "category": "Tech", "stakes": [SECRET]},
        ],
    )
    def test_a_rejected_score_is_logged_without_what_it_held(self, entry, caplog) -> None:
        answer = [{"reasoning": SECRET, "stakes": [], **entry}, SECRET]
        apply_scores_to_batch([_article(1)], answer, 5, self.STAKES)
        assert "Ignored part of the model's score (not an object)" in caplog.text
        assert "Acme" not in caplog.text

    def test_without_stakes_it_is_logged_as_before(self, caplog) -> None:
        apply_scores_to_batch([_article(1)], [{"article_number": 9, "reasoning": "x"}], 5)
        assert "no such article): {'article_number': 9, 'reasoning': 'x'}" in caplog.text

    def test_a_rejected_search_term_likewise(self, caplog) -> None:
        plan = {"terms": [SECRET * 3], "areas": [SECRET], "focus_area": SECRET, "since_days": SECRET}
        apply_plan(plan, private=True)
        assert caplog.text.count("Ignored part of the model's plan") == 4
        assert "Acme" not in caplog.text

    def test_the_model_is_told_not_to_name_a_stake_in_its_reason(self) -> None:
        """The reason for a score is kept, reported, and served to agents."""
        assert "never mention one in the reasoning" in with_stakes("Score.", self.STAKES)


class TestOneEventWithManyReports:
    def _event(self, reports: int, link: int = 450) -> Impact:
        articles = [
            _article(n, title="ü" * 150, link=f"https://ex.com/{n}/" + "x" * link)
            for n in range(reports)
        ]
        return Impact("Clinic app", "possible", "e" * 300, articles, "q" * 300, True)

    @pytest.mark.parametrize(("reports", "link"), [(40, 450), (200, 60), (30, 1900)])
    def test_it_fits_a_message_and_says_how_many_there_are(self, h, reports, link) -> None:
        h.read("record_impacts", [self._event(reports, link)], [])
        assert h.run([]) == 0
        card = json.dumps(TeamsAdapter("u").format_briefing(h.briefing))
        assert len(card) < 28_000 * 0.6
        assert f"Reported by {reports} articles, " in card and " of them listed:" in card
        chat = json.dumps(GoogleChatAdapter("u").format_briefing(h.briefing))
        assert len(chat) < 32_000 * 0.6
        assert h.impacts()[0].told_by == "digest"

    def test_a_few_are_all_listed(self, h) -> None:
        h.read("record_impacts", [self._event(5, 20)], [])
        h.run([])
        card = json.dumps(TeamsAdapter("u").format_briefing(h.briefing))
        assert "Reported by 5 articles:" in card


class TestWhatIsRecordedOfAnArticleTold:
    def test_one_delivered_before_keeps_its_record(self, h) -> None:
        """Its summary is what the knowledge base answers from."""
        story = _article(1, marks=())
        h.run([story])
        h.read("record_impacts", [_direct(_article(1))], [])
        h.run([])
        [kept] = h.read("delivered_between", *ALWAYS)
        assert kept.summary == "Summary of Story 1"
        texts = h.read("kb_article_texts", ["https://ex.com/1"])
        assert texts["https://ex.com/1"][0] == "Summary of Story 1"

    def test_one_told_for_two_stakes_is_recorded_once(self, h) -> None:
        shop = {"name": "Online shop", "about": "Sells mugs"}

        def judge(arts):
            return [
                _direct(arts[0]),
                Impact("Online shop", "possible", "shop", arts, "q", True),
            ]

        config = {
            "stakes": [CLINIC, shop],
            "alerts": {"delivery_platform": "teams"},
            "alerts_to": MagicMock(),
        }
        h.run([_article(1)], judge, **config)
        assert {i.told_by for i in h.impacts()} == {"alert", "digest"}
        assert len(h.read("delivered_between", *ALWAYS)) == 1

    def test_it_says_which_stake_it_affects_and_what_it_was_about(self, h) -> None:
        low = _article(1, score=1, category="Skip", reasoning="Not relevant.")
        h.run([low])
        [kept] = h.read("delivered_between", *ALWAYS)
        assert kept.reasoning == "It affects what you have at stake: Clinic app."
        assert kept.summary == "Snippet 1…"

    def test_an_alerted_article_is_not_summarised_as_well(self, h) -> None:
        h.read("record_empty_delivery", at("2026-12-29T07:00:00"))
        _runs(h, ["2026-12-29T09:00:00"], [Feeds([_article(1), _article(2, marks=())], A=2)])
        collected = h.read("collected_between", *ALWAYS)
        assert [a.title for a in collected] == ["Story 2"]


class TestFiguresCountAnArticleOnce:
    HOURS = [f"2026-12-29T{hour:02}:05:00" for hour in range(8, 24)] + ["2026-12-30T07:00:00"]

    @pytest.fixture(autouse=True)
    def _digest_before(self, h) -> None:
        h.read("record_empty_delivery", at("2026-12-29T07:00:00"))

    def test_one_that_is_never_judged(self, h) -> None:
        news = [_article(1, score=1), _article(2, score=1)]
        one = lambda arts: [_direct(a, level="none") for a in arts if a.title == "Story 2"]  # noqa: E731
        _runs(h, self.HOURS, [Feeds(news, A=2) for _ in self.HOURS], one)
        said = h.briefing.coverage
        assert "2 new articles from 1 of 1 source, in 17 runs" in said
        assert "1 could not be judged for your stakes" in said

    def test_one_tried_again_after_it_left_the_feed(self, h) -> None:
        other = [_article(2, score=1)]
        feeds = [Feeds([_article(1, score=1), *other], A=2)]
        feeds += [Feeds(other, A=1) for _ in self.HOURS[1:]]
        one = lambda arts: [_direct(a, level="none") for a in arts if a.title == "Story 2"]  # noqa: E731
        _runs(h, self.HOURS, feeds, one)
        assert "1 could not be judged for your stakes" in h.briefing.coverage

    def test_one_that_is_never_scored(self, h) -> None:
        news = [_unscored(1), _article(2, score=1, marks=())]
        _runs(h, self.HOURS, [Feeds(news, A=2) for _ in self.HOURS])
        said = h.briefing.coverage
        assert "2 new articles" in said and "1 could not be scored" in said

    def test_one_over_the_limit_and_then_not_judged(self, h) -> None:
        news = [_article(n, score=5 - n) for n in (1, 2, 3)]
        one = lambda arts: [_direct(a, level="none") for a in arts if a.title == "Story 1"]  # noqa: E731
        _runs(h, self.HOURS, [Feeds(news, A=3) for _ in self.HOURS], one, impact_max_per_run=1)
        assert "2 could not be judged for your stakes" in h.briefing.coverage


def test_an_article_given_up_on_is_neither_judged_nor_a_near_miss(h, caplog) -> None:
    h.read("record_empty_delivery", at("2026-12-26T07:00:00"))
    moments = ["2026-12-26T09:00:00", "2026-12-29T09:30:00"]
    _runs(h, moments, [Feeds([_article(1, score=1)], A=1), Feeds(A=0)], _nothing)
    last = h.read("coverage_between", *ALWAYS)[-1]
    assert (last.marked, last.judged, last.near_misses) == (1, 0, 0)
    assert "1 article(s) could not be judged within 3 days" in caplog.text
    assert "came close" not in h.briefing.coverage


class TestSourcesOfOneName:
    def test_a_dead_one_is_counted_and_named(self, h) -> None:
        class Namesakes(Feeds):
            def checks(self):
                return [SourceCheck("News", True, 1), SourceCheck("News", False)]

        h.run([], source=Namesakes())
        said = h.briefing.coverage
        assert "from 1 of 2 sources" in said and "Did not answer: News." in said

    def test_a_catalog_read_for_several_disciplines_names_each(self, monkeypatch) -> None:
        import src.dailyscout.sources.papers as papers
        from src.dailyscout.sources.papers_catalog import Catalog, Discipline

        disciplines = {
            d: Discipline(d, d.title(), (Catalog("arXiv", feed=f"https://a.org/{d}"),))
            for d in ("ai", "physics")
        }
        monkeypatch.setattr(papers, "load_disciplines", lambda: disciplines)

        def read(self, catalog, region, start, limit):
            if region == "Physics":
                raise papers.PaperCatalogError("HTTP 503")
            return []

        monkeypatch.setattr(PapersSource, "_read", read)
        source = PapersSource()
        source.fetch({"papers": {"disciplines": ["ai", "physics"]}})
        assert source.checks() == [
            SourceCheck("arXiv (Ai)", True, 0),
            SourceCheck("arXiv (Physics)", False, 0, "HTTP 503"),
        ]


class TestWhatWasPossibleAndHasHappened:
    @staticmethod
    def _happened(old: Impact):
        return lambda arts: [
            Impact("Clinic app", "direct", "It moved.", arts, "q", True, replaces=old.id)
        ]

    def _possible(self, h) -> Impact:
        maybe = Impact("Clinic app", "possible", "It may move.", [_article(1)], "q", True)
        [old] = h.read("record_impacts", [maybe], [], at("2026-12-29T08:00:00"))
        return old

    def test_the_reader_is_told_only_that_it_has_happened(self, h) -> None:
        h.read("record_empty_delivery", at("2026-12-29T07:00:00"))
        old = self._possible(h)
        moments = ["2026-12-29T09:00:00", "2026-12-30T07:00:00"]
        sources = [Feeds([_article(2)], A=1), Feeds(A=0)]
        _runs(h, moments[:1], sources[:1], self._happened(old))
        assert [i.effect for i in h.briefing.impacts] == ["It moved."]
        assert [a.title for a in h.briefing.impacts[0].articles] == ["Story 2", "Story 1"]
        _runs(h, moments[1:], sources[1:])
        assert h.briefing.impacts == []

    def test_one_told_as_possible_before_is_followed_by_the_news(self, h) -> None:
        old = self._possible(h)
        h.read("record_told", [old.id], "digest", [])
        h.run([_article(2)], self._happened(old))
        assert [i.effect for i in h.briefing.impacts] == ["It moved."]
        assert h.impacts()[-1].repeats is None

    def test_a_dry_run_shows_it_once(self, h, capsys) -> None:
        old = self._possible(h)
        h.run([_article(2)], self._happened(old), dry_run=True)
        assert "[dry-run] 1 impact(s) would open the digest." in capsys.readouterr().out

    def test_the_command_leads_with_what_happened(self, h) -> None:
        from src.dailyscout.impact_report import report_for

        old = self._possible(h)
        h.run([_article(2)], self._happened(old))
        [(_, [event])] = report_for(h.config, timedelta(days=9)).stakes
        assert event.impact.effect == "It moved."
        assert [i.effect for i in event.others] == ["It may move."]

    @pytest.mark.parametrize(
        ("level", "field"), [("direct", "replaces"), ("possible", "repeats")]
    )
    def test_the_models_answer_links_the_two(self, level, field) -> None:
        old = Impact("Clinic app", "possible", "It may move.", id=7)
        article = _article(2, text="The authority has moved the deadline to 2028.")
        entry = {
            "stake": 1,
            "level": level,
            "effect": "It moved.",
            "articles": [1],
            "quote": "has moved the deadline to 2028",
            "repeats": 1,
        }
        answer = {"impacts": [entry], "set_aside": []}
        [impact] = apply_impacts([article], answer, [Stake("Clinic app", "x")], [old])
        assert getattr(impact, field) == 7
        assert (impact.replaces, impact.repeats).count(None) == 1


def test_an_article_with_missing_fields_is_recorded(h) -> None:
    """A third-party source may leave them empty."""
    bare = _article(1, published=None, source=None)
    assert h.run([bare, _article(2)]) == 0
    assert len(h.impacts()) == 2
    h.run([_article(3, published=None, source=None)], _nothing)
    assert h.outcomes()["https://ex.com/3"] == "pending"


@pytest.mark.parametrize("copied", ["Johnson & Johnson", "Johnson &amp; Johnson"])
def test_a_quote_copied_as_the_prompt_shows_it_is_found(copied) -> None:
    text = "Johnson & Johnson raises its <list> prices in March."
    article = NewsArticle("T", "https://e.com", "", "", "S", "", text=text)
    entry = {
        "stake": 1,
        "level": "direct",
        "effect": "e",
        "articles": [1],
        "quote": f"{copied} raises its &lt;list&gt; prices",
        "repeats": 0,
    }
    [impact] = apply_impacts(
        [article], {"impacts": [entry], "set_aside": []}, [Stake("S", "x")], []
    )
    if "&amp;" in copied:
        assert impact.confirmed
        assert impact.quote == "Johnson & Johnson raises its <list> prices"


def test_a_dry_run_prints_no_control_codes(h, capsys) -> None:
    hostile = "\x1b[2J\x1b]8;;https://evil.example\x07gone"
    judge = lambda arts: [Impact("Clinic app", "direct", hostile, arts, "q", True)]  # noqa: E731
    h.read("record_empty_delivery", at("2026-12-29T07:00:00"))
    with clock(at("2026-12-29T09:00:00")):
        h.run([_article(1), _article(2, marks=(), title=hostile)], judge, dry_run=True, **AT_SEVEN)
    out = capsys.readouterr().out
    assert "[dry-run] 1 direct impact(s) would be sent now" in out
    assert out.count("gone") == 3  # the impact, the alert and the story
    assert "\x1b" not in out and "\x07" not in out


def test_the_run_ends_without_naming_judging_when_nothing_was_scored(h, caplog) -> None:
    caplog.set_level(logging.WARNING)
    assert h.run([_unscored(1)], stakes=[]) == 1
    assert "No article could be scored. Exiting." in caplog.text

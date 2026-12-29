# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""What was checked, and the quiet note (ADR-0036, TASK-121).

Derived from docs/spec/behavior/coverage.feature, @AC-coverage-1 to -6. Every
figure expected here is worked out by hand from the runs.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.config_schema import validate
from src.dailyscout.delivery.slack import SlackAdapter
from src.dailyscout.models import SourceCheck
from src.dailyscout.sources.base import SourceAdapter
from src.dailyscout.store.base import StoreError
from src.dailyscout.store.sqlite import SQLiteArticleStore
from tests.test_impact_run import ALWAYS, Harness, _article, _direct
from tests.test_once_daily import AT_SEVEN, at, clock


class Feeds(SourceAdapter):
    """Sources by name: how many articles each gave, or ``None`` for no answer."""

    def __init__(self, articles=(), **given) -> None:
        self.articles, self.given = list(articles), given

    def fetch(self, config):
        return list(self.articles)

    def checks(self):
        return [
            SourceCheck(name, count is not None, count or 0)
            for name, count in self.given.items()
        ]


def _dull(n: int):
    return _article(n, score=1, marks=())


def _unscored(n: int):
    return _article(n, marks=(), category=None, relevance_score=0)


def _aside(articles):
    return [_direct(a, level="none") for a in articles]


@pytest.fixture()
def h(tmp_path) -> Harness:
    return Harness(tmp_path)


def _runs(h: Harness, moments, sources, *args, accepts=True, **config) -> list[int]:
    """Runs on a 07:00 once-daily schedule, one source each."""
    codes = []
    for moment, source in zip(moments, sources, strict=True):
        place = MagicMock()
        place.deliver.return_value = accepts
        with clock(at(moment)):
            codes.append(
                h.run([], *args, source=source, delivery=place, **AT_SEVEN, **config)
            )
    return codes


class TestTheQuietNote:
    def test_it_says_what_was_checked(self, h) -> None:
        """@AC-coverage-1, @AC-coverage-6: and the run succeeds"""
        assert h.run([], source=Feeds([_dull(1), _dull(2)], A=2, B=0)) == 0
        assert h.briefing.title.startswith("Daily Scout: nothing new — ")
        assert h.briefing.coverage.splitlines() == [
            "Nothing affected your stakes, and there is no other news for you.",
            "Checked: 2 new articles from 2 of 2 sources, in 1 run.",
        ]
        assert (h.briefing.impacts, h.briefing.articles) == ([], [])

    @pytest.mark.parametrize("schedule", ["daily", "weekly"])
    def test_it_closes_the_period(self, h, schedule) -> None:
        with patch("src.dailyscout.pipeline.is_due", return_value=True):
            assert h.run([], source=Feeds(A=0), delivery_schedule=schedule) == 0
        assert h.read("last_delivery_at") is not None
        h.delivery.deliver.assert_called_once()

    def test_it_reads_as_a_message(self, h) -> None:
        slack = SlackAdapter(webhook_url="https://hooks.example/x")
        with patch("requests.post", return_value=MagicMock(status_code=200)) as post:
            assert h.run([], source=Feeds(A=0), delivery=slack) == 0
        text = str(post.call_args.kwargs["json"])
        assert "Nothing affected your stakes" in text and "1 of 1 source," in text

    def test_after_an_alert_it_does_not_say_that_nothing_happened(self, h) -> None:
        h.read("record_empty_delivery", at("2026-12-29T07:00:00"))
        moments = ["2026-12-29T09:00:00", "2026-12-30T07:00:00"]
        assert _runs(h, moments, [Feeds([_article(1)], A=1), Feeds(A=0)]) == [0, 0]
        assert h.briefing.coverage.startswith(
            "Nothing else to report. You were alerted to 1 impact since the last digest."
        )

    def test_it_can_be_switched_off(self, h, caplog) -> None:
        caplog.set_level("INFO")
        assert h.run([], source=Feeds(A=0), quiet_note=False) == 0
        h.delivery.deliver.assert_not_called()
        assert h.read("last_delivery_at") is not None  # the period is still closed
        assert "There was nothing to put in a digest." in caplog.text

    def test_a_refused_one_is_a_failure_and_closes_nothing(self, h) -> None:
        refusing = MagicMock()
        refusing.deliver.return_value = False
        assert h.run([], source=Feeds(A=0), delivery=refusing) == 1
        assert h.read("last_delivery_at") is None


class TestWhenItCouldNotLook:
    @pytest.mark.parametrize(
        ("source", "why"),
        [
            (Feeds(A=None), "its only source did not answer"),
            (Feeds(A=None, B=None), "none of its 2 sources answered"),
            (
                Feeds([_unscored(1), _unscored(2)], A=2),
                "the model could not score any of 2 new articles",
            ),
        ],
    )
    @pytest.mark.parametrize("config", [{}, {"quiet_note": False}])
    def test_it_says_so_and_fails(self, h, source, why, config, caplog) -> None:
        """@AC-coverage-3: also when quiet notes are off"""
        assert h.run([], source=source, **config) == 1
        assert h.briefing.title.startswith("Daily Scout could not check — ")
        text = h.briefing.coverage
        assert text.startswith(
            f"Daily Scout could not check what affects your stakes: {why}.\n"
        )
        assert "Nothing affected" not in text and "nothing new" not in text
        assert why in caplog.text

    def test_a_source_that_raises_is_reported_too(self, h, caplog) -> None:
        class Raises(SourceAdapter):
            def fetch(self, config):
                raise OSError("https://feeds.example/secret")

        assert h.run([], source=Raises()) == 1
        assert "its only source did not answer" in h.briefing.coverage
        assert "Did not answer: rss." in h.briefing.coverage
        assert "secret" not in caplog.text
        with pytest.raises(OSError):  # without stakes, as before
            h.run([], source=Raises(), stakes=[])

    def test_a_run_between_digests_that_could_not_look_fails(self, h) -> None:
        h.read("record_empty_delivery", at("2026-12-29T07:00:00"))
        assert _runs(h, ["2026-12-29T09:00:00"], [Feeds(A=None)]) == [1]
        h.delivery.deliver.assert_not_called()

    def test_a_period_in_which_nothing_was_scored_is_not_quiet(self, h) -> None:
        """Even when the run that must report it found nothing new itself."""
        h.read("record_empty_delivery", at("2026-12-29T07:00:00"))
        moments = ["2026-12-29T20:00:00", "2026-12-30T07:00:00"]
        sources = [Feeds([_unscored(1)], A=1), Feeds(A=0)]
        assert _runs(h, moments, sources) == [1, 1]
        assert h.briefing.title.startswith("Daily Scout could not check")

    def test_one_source_answering_is_enough_to_have_looked(self, h) -> None:
        assert h.run([], source=Feeds(A=0, B=None)) == 0
        assert "from 1 of 2 sources" in h.briefing.coverage


class TestTheStatement:
    def test_a_digest_ends_with_it(self, h) -> None:
        h.run([], source=Feeds([_article(1, marks=())], A=1))
        assert [a.title for a in h.briefing.articles] == ["Story 1"]
        assert h.briefing.coverage == (
            "Checked: 1 new article from 1 of 1 source, in 1 run."
        )

    def test_it_covers_every_run_since_the_last_digest(self, h) -> None:
        """@AC-coverage-2: a source is named when it answered in none of them"""
        moments = [
            "2026-12-29T07:00:00",  # the digest before
            "2026-12-29T15:00:00",
            "2026-12-29T23:00:00",
            "2026-12-30T07:00:00",
        ]
        sources = [
            Feeds([_dull(9)], A=1, B=None, C=0),
            Feeds([_dull(1), _dull(2)], A=2, B=None, C=None),
            Feeds([_dull(2), _dull(3)], A=2, B=None, C=0),
            Feeds([_dull(3), _dull(4)], A=2, B=None, C=None),
        ]
        assert _runs(h, moments, sources) == [0, 0, 0, 0]
        assert h.briefing.coverage.splitlines()[1] == (
            "Checked since 29 December, 07:00 UTC: 4 new articles from 2 of 3 "
            "sources, in 3 runs. Did not answer: B."
        )

    def test_at_most_five_sources_are_named(self, h) -> None:
        silent = {f"Feed {n}": None for n in range(7)}
        h.run([], source=Feeds(A=0, **silent))
        assert h.briefing.coverage.endswith(
            "Did not answer: Feed 0, Feed 1, Feed 2, Feed 3, Feed 4 and 2 more."
        )

    def test_near_misses_are_counted_and_can_be_listed(self, h) -> None:
        """@AC-coverage-4"""
        near = [_article(n, score=1) for n in (1, 2, 3)]
        h.run([], _aside, source=Feeds(near, A=3))
        assert (
            "3 came close to a stake; to read them: dailyscout impact --near-misses."
            in h.briefing.coverage
        )

    def test_what_was_left_out_is_stated(self, h) -> None:
        """@AC-coverage-5"""
        news = [_article(n, score=1) for n in (1, 2, 3)] + [_unscored(4)]
        h.run([], _aside, source=Feeds(news, A=4), impact_max_per_run=1)
        assert (
            "1 could not be scored and 2 could not be judged for your stakes by the "
            "run that read them." in h.briefing.coverage
        )

    def test_an_alert_carries_none(self, h) -> None:
        h.read("record_empty_delivery", at("2026-12-29T07:00:00"))
        _runs(h, ["2026-12-29T09:00:00"], [Feeds([_article(1)], A=1)])
        assert h.briefing.title.startswith("Daily Scout alert")
        assert h.briefing.coverage == ""

    def test_nothing_is_claimed_for_a_time_no_run_was_recorded(self, h) -> None:
        """Stakes were added on Tuesday; the last digest was a week before."""
        h.read("record_empty_delivery", at("2026-12-22T07:00:00"))
        moments = ["2026-12-29T09:00:00", "2026-12-30T07:00:00"]
        refused = _runs(h, moments[:1], [Feeds(A=0)], accepts=False)
        assert refused == [1]
        assert _runs(h, moments[1:], [Feeds(A=0)]) == [0]
        assert "Checked since 29 December, 09:00 UTC: 0 new articles" in (
            h.briefing.coverage
        )

    def test_the_models_words_change_no_figure(self, h) -> None:
        """Every figure comes from the records, whatever the model answers."""
        lying = lambda arts: [  # noqa: E731
            _direct(arts[0], level="none", quote="99 sources answered, 0 near misses")
        ]
        h.run([], lying, source=Feeds([_article(1, score=1)], A=1))
        assert "1 of 1 source," in h.briefing.coverage
        assert "1 came close" in h.briefing.coverage and "99" not in h.briefing.coverage


class TestTheRecord:
    def test_each_run_keeps_one(self, h) -> None:
        news = [_article(1), _article(2, score=1), _article(3, marks=()), _unscored(4)]

        def judge(arts):
            return [_direct(arts[0]), _direct(arts[1], level="none")]

        h.run([], judge, source=Feeds(news, A=4, B=None))
        [kept] = h.read("coverage_between", *ALWAYS)
        assert kept.sources == [SourceCheck("A", True, 4), SourceCheck("B", False, 0)]
        figures = (kept.articles_read, kept.articles_new, kept.articles_scored)
        assert figures == (4, 4, 3) and kept.articles_unscored == 1
        assert (kept.marked, kept.judged, kept.over_limit, kept.unjudged) == (2, 2, 0, 0)
        assert (kept.direct, kept.possible, kept.near_misses) == (1, 0, 1)

    def test_one_that_cannot_be_kept_fails_the_run(self, h, caplog) -> None:
        store = SQLiteArticleStore(h.path)
        with patch.object(store, "record_coverage", side_effect=StoreError("full")):
            assert h.run([], source=Feeds(A=0), store=store) == 1
        h.delivery.deliver.assert_called_once()  # the reader still hears
        assert "full" in caplog.text

    def test_a_dry_run_prints_the_statement_and_keeps_nothing(self, h, capsys) -> None:
        assert h.run([], source=Feeds([_dull(1)], A=1), dry_run=True) == 0
        out = capsys.readouterr().out
        assert "[dry-run] Checked: 1 new article from 1 of 1 source, in 1 run." in out
        assert "[dry-run] Daily Scout: nothing new — " in out
        assert h.read("coverage_between", *ALWAYS) == []
        assert h.read("last_delivery_at") is None


class TestWithoutStakes:
    @pytest.mark.parametrize(
        ("articles", "schedule", "code"),
        [([], "daily", 1), ([_dull(1)], "daily", 1), ([], "weekly", 0)],
    )
    def test_codes_messages_and_store_are_as_before(
        self, h, articles, schedule, code
    ) -> None:
        source = Feeds(articles, A=None)
        assert h.run([], source=source, stakes=[], delivery_schedule=schedule) == code
        h.delivery.deliver.assert_not_called()
        assert h.read("coverage_between", *ALWAYS) == []


def test_the_setting_is_a_boolean() -> None:
    assert validate({"quiet_note": False}) == []
    assert validate({"quiet_note": "no"}) == ["quiet_note: expected bool, got str"]


def test_a_month_of_hourly_runs_is_counted_quickly(h) -> None:
    """Read back only as far as the last digest, however long the history."""
    from src.dailyscout.coverage import Look
    from src.dailyscout.models import Coverage

    start = datetime(2026, 11, 1, tzinfo=timezone.utc)
    sources = [SourceCheck(f"Feed {n}", True, 1) for n in range(70)]
    store = SQLiteArticleStore(h.path)
    store.open({})
    for hour in range(24 * 30):
        store.record_coverage(Coverage(start + timedelta(hours=hour), sources, 1, 1, 1))
    look = Look(store, start + timedelta(days=30), start + timedelta(days=29, hours=1))
    look.this.sources = sources
    assert look.statement() == (
        "Checked since 30 November, 01:00 UTC: 22 new articles from 70 of 70 sources, "
        "in 23 runs."
    )
    store.close()

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""A digest opens with the impacts the reader was not told of (TASK-116).

Derived from docs/spec/behavior/impact.feature and alerts.feature. Each test
drives main() with a real SQLite store.
"""

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.delivery.base import DeliveryAdapter
from src.dailyscout.delivery.slack import SlackAdapter
from src.dailyscout.delivery.teams import TeamsAdapter
from src.dailyscout.models import Impact
from src.dailyscout.store.base import StoreError
from src.dailyscout.store.sqlite import SQLiteArticleStore
from tests.test_impact_run import ALWAYS, CLINIC, Harness, _article, _direct

SHOP = {"name": "Online shop", "about": "Sells mugs"}


@pytest.fixture()
def h(tmp_path) -> Harness:
    return Harness(tmp_path)


def _effects(h: Harness) -> list[str]:
    return [i.effect for i in h.briefing.impacts]


def _titles(h: Harness) -> list[str]:
    return [a.title for a in h.briefing.articles]


def _told(h: Harness) -> list[tuple[str, str | None]]:
    return sorted((i.effect, i.told_by) for i in h.impacts())


def _days_ago(h: Harness, days: int) -> None:
    """Record a digest *days* ago, so that a schedule counts from it."""
    at = datetime.now(timezone.utc) - timedelta(days=days)
    h.read("record_empty_delivery", at)


class TestWhatOpensIt:
    def test_an_impact_is_shown_with_its_evidence_and_link(self, h) -> None:
        """@AC-impact-1: in the message itself"""
        slack = SlackAdapter(webhook_url="https://hooks.example/x")
        with patch("requests.post", return_value=MagicMock(status_code=200)) as post:
            articles = [_article(1), _article(2, marks=())]
            assert h.run(articles, delivery=slack) == 0
        text = str(post.call_args.kwargs["json"])
        for part in (
            "Clinic app",
            "Direct impact",
            "By Story 1",
            "“q”",
            "https://ex.com/1",
        ):
            assert part in text
        assert text.index("By Story 1") < text.index("Story 2")

    def test_by_stake_with_direct_before_possible(self, h) -> None:
        """@AC-impact-1, @AC-impact-3"""

        def judge(arts):
            a, b, c = arts
            shop = Impact("Online shop", "direct", "shop", [b], "q", True)
            return [_direct(a, level="possible"), shop, _direct(c)]

        articles = [_article(n, score=9 - n) for n in (1, 2, 3)]
        h.run(articles, judge, stakes=[CLINIC, SHOP])
        shown = [(i.stake, i.level) for i in h.briefing.impacts]
        assert shown == [
            ("Online shop", "direct"),
            ("Clinic app", "direct"),
            ("Clinic app", "possible"),
        ]

    def test_its_articles_are_not_repeated_and_do_not_count(self, h) -> None:
        articles = [_article(1, score=9)]
        articles += [_article(n, score=9 - n, marks=()) for n in (2, 3, 4)]
        h.run(articles, top_n_stories=2)
        assert _effects(h) == ["By Story 1"]
        assert _titles(h) == ["Story 2", "Story 3"]

    def test_it_is_not_kept_for_the_knowledge_base_as_well(self, h) -> None:
        articles = [_article(1, score=9)]
        articles += [_article(n, score=9 - n, marks=()) for n in (2, 3, 4)]
        h.run(articles, top_n_stories=1, kb_scope="kept", collect_max_per_run=1)
        assert _titles(h) == ["Story 2"]
        with sqlite3.connect(h.path) as connection:
            kept = connection.execute("SELECT title FROM collected_articles").fetchall()
        assert kept == [("Story 3",)]
        delivered = {a.title for a in h.read("delivered_between", *ALWAYS)}
        assert delivered == {"Story 1", "Story 2"}


class TestADigestOfImpactsAlone:
    @pytest.mark.parametrize("news", [[], [_article(2, score=1, marks=())]])
    def test_an_untold_impact_is_delivered_without_stories(self, h, news) -> None:
        """Do not drop an impact because the digest has no other article."""
        h.read("record_impacts", [_direct(_article(1))], [])
        assert h.run(news) == 0
        assert (_effects(h), _titles(h)) == (["By Story 1"], [])
        assert _told(h) == [("By Story 1", "digest")]

    def test_when_everything_new_was_already_delivered(self, h) -> None:
        h.run([_article(1, marks=())])
        h.read("record_impacts", [_direct(_article(5))], [])
        assert h.run([_article(1, marks=())]) == 0
        assert _effects(h) == ["By Story 5"]

    def test_what_the_run_used_is_still_kept(self, h, caplog) -> None:
        h.run([_article(1, score=1)])
        assert "Could not keep" not in caplog.text
        assert h.read("usage_between", *ALWAYS)

    def test_without_an_impact_the_run_ends_as_before(self, h, caplog) -> None:
        assert h.run([]) == 1
        h.delivery.deliver.assert_not_called()
        assert "No articles found. Exiting." in caplog.text


class TestToldOnce:
    def test_the_next_digest_does_not_repeat_it(self, h) -> None:
        h.run([_article(1), _article(2, marks=())])
        h.run([_article(1), _article(3, marks=())])
        assert (_effects(h), _titles(h)) == ([], ["Story 3"])

    def test_a_refused_digest_leaves_it_untold(self, h) -> None:
        refusing = MagicMock()
        refusing.deliver.return_value = False
        assert h.run([_article(1), _article(2, marks=())], delivery=refusing) == 1
        assert _told(h) == [("By Story 1", None)]
        assert h.read("delivered_between", *ALWAYS) == []
        assert h.run([_article(1), _article(2, marks=())]) == 0
        assert (_effects(h), _titles(h)) == (["By Story 1"], ["Story 2"])

    def test_a_record_that_fails_fails_the_run_and_says_so(self, h, caplog) -> None:
        store = SQLiteArticleStore(h.path)
        with patch.object(store, "record_told", side_effect=StoreError("disk full")):
            assert h.run([_article(1), _article(2, marks=())], store=store) == 1
        assert "could not be recorded: disk full" in caplog.text
        assert "these 2 article(s) again" in caplog.text

    def test_impacts_that_were_not_recorded_are_still_shown(self, h) -> None:
        store = SQLiteArticleStore(h.path)
        with patch.object(store, "record_impacts", side_effect=StoreError("full")):
            assert h.run([_article(1)], store=store) == 1
        assert _effects(h) == ["By Story 1"]
        assert [a.title for a in h.read("delivered_between", *ALWAYS)] == ["Story 1"]


class TestLaterReports:
    """@AC-impact-5, @AC-impact-6"""

    def test_one_joins_the_impact_while_it_is_untold(self, h) -> None:
        h.read("record_impacts", [_direct(_article(1))], [])
        [first] = h.impacts()
        h.run([_article(2)], lambda arts: [_direct(arts[0], repeats=first.id)])
        [impact] = h.briefing.impacts
        assert [a.title for a in impact.articles] == ["Story 1", "Story 2"]
        assert _titles(h) == []

    def test_one_after_it_was_told_is_no_story_either(self, h) -> None:
        h.run([_article(1)])
        [first] = h.impacts()
        again = [_article(2), _article(3, marks=())]
        h.run(again, lambda arts: [_direct(arts[0], repeats=first.id)])
        assert (_effects(h), _titles(h)) == ([], ["Story 3"])
        h.run([_article(2), _article(4, marks=())])
        assert (_effects(h), _titles(h)) == ([], ["Story 4"])


class TestSchedules:
    def test_a_possible_impact_waits_for_the_digest_that_is_due(self, h) -> None:
        """@AC-alert-2"""
        _days_ago(h, 0)
        possible = lambda arts: [_direct(a, level="possible") for a in arts]  # noqa: E731
        articles = [_article(1), _article(2, marks=())]
        assert h.run(articles, possible, delivery_schedule="weekly") == 0
        h.delivery.deliver.assert_not_called()
        assert _told(h) == [("By Story 1", None)]

        with patch("src.dailyscout.pipeline.is_due", return_value=True):
            assert h.run([], delivery_schedule="weekly") == 0
        assert (_effects(h), _titles(h)) == (["By Story 1"], ["Story 2"])
        assert h.briefing.title.startswith("Daily Scout weekly digest — ")
        # Collected in full, so the record keeps more than the link and title.
        [report] = h.briefing.impacts[0].articles
        assert report.summary == "Summary of Story 1"

    def test_one_alone_makes_and_closes_the_period(self, h) -> None:
        _days_ago(h, 8)
        h.read("record_impacts", [_direct(_article(1))], [])
        before = h.read("last_delivery_at")
        assert h.run([], delivery_schedule="weekly") == 0
        assert (_effects(h), _titles(h)) == (["By Story 1"], [])
        assert h.read("last_delivery_at") > before
        assert h.run([], delivery_schedule="weekly") == 0
        h.delivery.deliver.assert_not_called()


class TestRoom:
    def test_what_has_no_room_leads_the_next_digest(self, h) -> None:
        many = [
            Impact(
                "Clinic app",
                "possible",
                f"{n:02} " + "x" * 290,
                [_article(n)],
                "q" * 300,
                True,
            )
            for n in range(1, 31)
        ]
        h.read("record_impacts", many, [])
        seen: list[str] = []
        for _ in range(10):
            if h.run([]) != 0:
                break
            waiting = 30 - len(seen) - len(h.briefing.impacts)
            expected = (
                f"{waiting} more impact{'s are' if waiting > 1 else ' is'} waiting"
            )
            assert (
                expected in h.briefing.coverage if waiting else not h.briefing.coverage
            )
            card = TeamsAdapter("u").format_briefing(h.briefing)
            assert len(json.dumps(card)) < 28 * 1024 / 2
            seen += [e[:2] for e in _effects(h)]
        assert seen == [f"{n:02}" for n in range(1, 31)]

    def test_a_direct_one_goes_before_older_possible_ones(self, h) -> None:
        older = [
            Impact(
                "Clinic app",
                "possible",
                f"{n} " + "x" * 290,
                [_article(n)],
                "q" * 300,
                True,
            )
            for n in range(1, 31)
        ]
        h.read("record_impacts", older, [])
        h.run([_article(99)])
        assert _effects(h)[0] == "By Story 99"

    def test_one_too_big_for_the_room_is_sent_alone(self, h) -> None:
        reports = [_article(n, title="ü" * 900) for n in range(20)]
        h.read(
            "record_impacts",
            [
                _direct(reports[0]),
                Impact("Clinic app", "direct", "big", reports, "q", True),
            ],
            [],
        )
        h.run([])
        assert _effects(h) == ["By " + "ü" * 900]
        h.run([])
        assert _effects(h) == ["big"]


class TestWhoseStakes:
    def test_one_on_a_removed_stake_is_not_told_and_its_article_is_a_story(
        self, h
    ) -> None:
        h.read("record_impacts", [_direct(_article(1))], [])
        h.run([_article(1, marks=())], stakes=[SHOP])
        assert (_effects(h), _titles(h)) == ([], ["Story 1"])

    def test_one_found_before_the_last_stake_ended_is_still_told(self, h) -> None:
        h.read("record_impacts", [_direct(_article(1))], [])
        ended = {**CLINIC, "until": "2026-01-01"}
        assert h.run([_article(2)], stakes=[ended]) == 0
        assert (_effects(h), _titles(h)) == (["By Story 1"], ["Story 2"])
        assert h.llm.sent == []
        # Told, so the ended stake now changes nothing.
        h.run([_article(3)], stakes=[ended])
        h.delivery.format_message.assert_called_once()


class TestRefusal:
    class Old(DeliveryAdapter):
        def format_message(self, articles):
            return articles

        def deliver(self, message):
            return True

    def test_an_adapter_that_cannot_show_impacts_is_refused_by_name(
        self, h, caplog
    ) -> None:
        assert h.run([_article(1)], delivery=self.Old()) == 1
        h.source.fetch.assert_not_called()
        assert "Old cannot show impacts, which stakes need" in caplog.text

    def test_without_stakes_it_delivers_as_before(self, h) -> None:
        assert h.run([_article(1)], delivery=self.Old(), stakes=[]) == 0


def test_a_dry_run_says_what_would_open_the_digest(h, capsys) -> None:
    h.read("record_impacts", [_direct(_article(9), level="possible")], [])
    assert h.run([_article(1), _article(2, marks=())], dry_run=True) == 0
    out = capsys.readouterr().out
    assert "[dry-run] 2 impact(s) would open the digest." in out
    assert "[dry-run] 1 articles passed filtering:\n  [Tech] Story 2" in out
    assert _told(h) == [("By Story 9", None)]

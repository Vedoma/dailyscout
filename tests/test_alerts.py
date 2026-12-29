# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Alerts: what interrupts the reader, how often and where (ADR-0035, TASK-117).

Derived from docs/spec/behavior/alerts.feature. Each test drives main() with a
real SQLite store. A weekly schedule that is not due stands for "no digest due".
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.delivery.base import DeliveryAdapter
from src.dailyscout.delivery.slack import SlackAdapter
from src.dailyscout.models import Impact
from src.dailyscout.plugins import MissingCredentialError
from src.dailyscout.store.base import StoreError
from src.dailyscout.store.sqlite import SQLiteArticleStore
from tests.test_impact_run import (
    ALWAYS,
    FakeLLM,
    Harness,
    _article,
    _direct,
)

WEEKLY = {"delivery_schedule": "weekly"}
ELSEWHERE = {"alerts": {"delivery_platform": "teams"}}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _place(accepts: bool = True) -> MagicMock:
    place = MagicMock()
    place.deliver.return_value = accepts
    return place


def _said(place: MagicMock) -> list[tuple[str, list[str], list[str]]]:
    """Each briefing *place* was given: its heading, impacts and stories."""
    return [
        (
            call.args[0].title.split(" — ")[0],
            [i.effect for i in call.args[0].impacts],
            [a.title for a in call.args[0].articles],
        )
        for call in place.format_briefing.call_args_list
    ]


def _told(h: Harness) -> dict[str, str | None]:
    return {i.effect: i.told_by for i in h.impacts()}


@pytest.fixture()
def h(tmp_path) -> Harness:
    """A weekly reader whose digest went out just now, so none is due."""
    harness = Harness(tmp_path)
    harness.config |= WEEKLY
    harness.read("record_empty_delivery", _now())
    return harness


class TestWhatInterrupts:
    def test_a_direct_impact_is_sent_at_once_with_its_evidence(self, h) -> None:
        """@AC-alert-1: in the message itself"""
        slack = SlackAdapter(webhook_url="https://hooks.example/x")
        with patch("requests.post", return_value=MagicMock(status_code=200)) as post:
            assert h.run([_article(1), _article(2, marks=())], delivery=slack) == 0
        [sent] = post.call_args_list
        text = str(sent.kwargs["json"])
        for part in (
            "Daily Scout alert — ",
            "Clinic app",
            "Direct impact",
            "By Story 1",
            "“q”",
            "https://ex.com/1",
            "Reported by 1 article",
        ):
            assert part in text
        assert "Story 2" not in text
        assert _told(h) == {"By Story 1": "alert"}

    @pytest.mark.parametrize(
        "less",
        [
            {"level": "possible"},
            {"confirmed": False, "quote": ""},
        ],
    )
    def test_nothing_less_than_a_confirmed_direct_one_does(self, h, less) -> None:
        """@AC-alert-2"""
        assert h.run([_article(1)], lambda arts: [_direct(arts[0], **less)]) == 0
        h.delivery.deliver.assert_not_called()
        assert _told(h) == {"By Story 1": None}

    def test_a_later_report_of_an_event_told_before_does_not(self, h) -> None:
        h.run([_article(1)])
        [first] = h.impacts()
        h.run([_article(2)], lambda arts: [_direct(arts[0], repeats=first.id)])
        h.delivery.deliver.assert_not_called()

    def test_one_message_carries_all_of_a_run(self, h) -> None:
        assert h.run([_article(1), _article(2)]) == 0
        assert _said(h.delivery) == [
            ("Daily Scout alert", ["By Story 1", "By Story 2"], [])
        ]

    def test_an_alert_carries_no_statement_of_what_was_checked(self, h) -> None:
        h.run([_article(n) for n in range(1, 6)])
        assert h.briefing.coverage == ""


class TestTheLimit:
    def test_alerts_stop_at_three_a_day_and_the_rest_opens_the_digest(self, h) -> None:
        """@AC-alert-3"""
        h.run([_article(n) for n in (1, 2, 3)])
        assert h.run([_article(4)]) == 0
        h.delivery.deliver.assert_not_called()
        assert _told(h)["By Story 4"] is None
        with patch("src.dailyscout.pipeline.is_due", return_value=True):
            h.run([])
        assert _said(h.delivery) == [("Daily Scout weekly digest", ["By Story 4"], [])]
        assert h.briefing.impacts[0].level == "direct"

    def test_it_counts_any_24_hours_not_the_calendar_day(self, h) -> None:
        old = [_direct(_article(n)) for n in (1, 2, 3)]
        ids = [i.id for i in h.read("record_impacts", old, [])]
        h.read("record_told", ids[:2], "alert", [], _now() - timedelta(hours=23))
        h.read("record_told", ids[2:], "alert", [], _now() - timedelta(hours=25))
        h.run([_article(4), _article(5)])
        assert _said(h.delivery) == [("Daily Scout alert", ["By Story 4"], [])]

    def test_a_digests_impacts_do_not_count(self, h) -> None:
        ids = [
            i.id
            for i in h.read(
                "record_impacts", [_direct(_article(n)) for n in range(1, 5)], []
            )
        ]
        h.read("record_told", ids, "digest", [])
        h.run([_article(9)])
        assert _said(h.delivery) == [("Daily Scout alert", ["By Story 9"], [])]

    def test_the_most_reported_go_first_then_the_longest_waiting(self, h) -> None:
        h.read("record_impacts", [_direct(_article(8)), _direct(_article(9))], [])

        def judge(arts):
            wide = Impact("Clinic app", "direct", "wide", arts[:2], "q", True)
            return [_direct(arts[2]), wide]

        h.run(
            [_article(n) for n in (1, 2, 3)], judge, alerts={"max_per_day": 2}
        )
        assert _said(h.delivery) == [("Daily Scout alert", ["wide", "By Story 8"], [])]

    def test_what_was_held_back_is_sent_when_there_is_room_again(self, h) -> None:
        """Whichever comes first: room for an alert, or the digest."""
        [held] = h.read(
            "record_impacts", [_direct(_article(1))], [], _now() - timedelta(days=2)
        )
        assert held.told_by is None
        h.run([])
        assert _said(h.delivery) == [("Daily Scout alert", ["By Story 1"], [])]

    def test_zero_switches_them_off(self, h) -> None:
        """@AC-alert-6"""
        off = {"alerts": {"max_per_day": 0}}
        assert h.run([_article(1)], **off) == 0
        h.delivery.deliver.assert_not_called()
        with patch("src.dailyscout.pipeline.is_due", return_value=True):
            h.run([], **off)
        assert _said(h.delivery) == [("Daily Scout weekly digest", ["By Story 1"], [])]


class TestToldOnce:
    def test_the_digest_repeats_neither_the_impact_nor_its_article(self, h) -> None:
        """@AC-alert-4"""
        h.run([_article(1), _article(2, marks=())])
        with patch("src.dailyscout.pipeline.is_due", return_value=True):
            assert h.run([_article(3, marks=())]) == 0
        [(_, impacts, stories)] = _said(h.delivery)
        assert impacts == [] and sorted(stories) == ["Story 2", "Story 3"]

    def test_its_articles_are_recorded_in_full_as_delivered(self, h) -> None:
        h.run([_article(1), _article(2, marks=())])
        [delivered] = h.read("delivered_between", *ALWAYS)
        assert (delivered.title, delivered.description) == ("Story 1", "Snippet 1")
        h.run([_article(1)])
        assert h.llm.scored == []  # so it is never paid for again

    def test_an_alert_does_not_put_off_the_digest(self, h) -> None:
        before = h.read("last_delivery_at")
        h.run([_article(1)])
        assert h.read("last_delivery_at") == before

    @pytest.mark.parametrize("raises", [False, True])
    def test_a_refused_one_is_sent_by_the_next_run(self, h, raises, caplog) -> None:
        """@AC-alert-5"""
        refusing = _place(accepts=False)
        if raises:
            refusing.deliver.side_effect = OSError("https://hooks.example/secret")
        assert h.run([_article(1)], delivery=refusing) == 1
        assert _told(h) == {"By Story 1": None}
        assert "still count as not told" in caplog.text
        assert "secret" not in caplog.text
        assert h.run([]) == 0
        assert _said(h.delivery) == [("Daily Scout alert", ["By Story 1"], [])]
        assert _told(h) == {"By Story 1": "alert"}

    def test_a_refused_one_opens_a_digest_that_comes_first(self, h) -> None:
        """@AC-alert-5"""
        h.run([_article(1)], delivery=_place(accepts=False))
        with patch("src.dailyscout.pipeline.is_due", return_value=True):
            h.run([])
        assert _said(h.delivery) == [("Daily Scout weekly digest", ["By Story 1"], [])]

    def test_one_that_cannot_be_recorded_fails_the_run_and_says_so(
        self, h, caplog
    ) -> None:
        store = SQLiteArticleStore(h.path)
        with patch.object(store, "record_told", side_effect=StoreError("disk full")):
            assert h.run([_article(1)], store=store) == 1
        h.delivery.deliver.assert_called_once()
        assert "The alert was sent, but could not be recorded: disk full" in caplog.text
        assert "It may be sent again" in caplog.text


class TestWhere:
    def test_a_digest_due_at_the_same_place_is_the_only_message(self, h) -> None:
        """@AC-alert-11"""
        with patch("src.dailyscout.pipeline.is_due", return_value=True):
            assert h.run([_article(1), _article(2, marks=())]) == 0
        assert _said(h.delivery) == [
            ("Daily Scout weekly digest", ["By Story 1"], ["Story 2"])
        ]
        assert _told(h) == {"By Story 1": "digest"}

    def test_a_daily_run_at_the_same_place_sends_one_message(self, h) -> None:
        """Every daily run is due, so its impacts always open the digest."""
        assert h.run([_article(1)], delivery_schedule="daily") == 0
        assert _said(h.delivery) == [("Daily Scout digest", ["By Story 1"], [])]

    @pytest.mark.parametrize("schedule", ["daily", "weekly"])
    def test_alerts_can_go_elsewhere_and_go_first(self, h, schedule) -> None:
        """@AC-alert-7, with a digest due"""
        order, digest, alerts = [], _place(), _place()
        digest.deliver.side_effect = lambda _: order.append("digest") or True
        alerts.deliver.side_effect = lambda _: order.append("alert") or True
        config = {**ELSEWHERE, "delivery_schedule": schedule}
        with patch("src.dailyscout.pipeline.is_due", return_value=True):
            articles = [_article(1), _article(2, marks=())]
            assert h.run(articles, delivery=digest, alerts_to=alerts, **config) == 0
        assert order == ["alert", "digest"]
        assert _said(alerts) == [("Daily Scout alert", ["By Story 1"], [])]
        [(_, impacts, stories)] = _said(digest)
        assert (impacts, stories) == ([], ["Story 2"])
        assert _told(h) == {"By Story 1": "alert"}

    def test_a_refused_alert_does_not_stop_the_digest_which_carries_it(self, h) -> None:
        with patch("src.dailyscout.pipeline.is_due", return_value=True):
            code = h.run(
                [_article(1), _article(2, marks=())],
                alerts_to=_place(accepts=False),
                **ELSEWHERE,
            )
        assert code == 1  # an alert was lost on its way, so the run says so
        [(_, impacts, stories)] = _said(h.delivery)
        assert (impacts, stories) == (["By Story 1"], ["Story 2"])
        assert _told(h) == {"By Story 1": "digest"}

    def test_a_refused_digest_does_not_undo_the_alert(self, h) -> None:
        with patch("src.dailyscout.pipeline.is_due", return_value=True):
            code = h.run(
                [_article(1), _article(2, marks=())],
                delivery=_place(accepts=False),
                alerts_to=_place(),
                **ELSEWHERE,
            )
        assert code == 1
        assert _told(h) == {"By Story 1": "alert"}

    def test_a_daily_run_whose_only_news_was_the_alert_succeeds(self, h) -> None:
        alerts = _place()
        config = {**ELSEWHERE, "delivery_schedule": "daily"}
        assert h.run([_article(1)], alerts_to=alerts, **config) == 0
        alerts.deliver.assert_called_once()
        # The digest's place hears that there is nothing else, and why not.
        assert _said(h.delivery) == [("Daily Scout: nothing new", [], [])]
        assert "You were alerted to 1 impact since" in h.briefing.coverage


class TestBeforeFetching:
    def test_a_missing_credential_is_named(self, h, caplog) -> None:
        def create(config):
            if config.get("delivery_platform") == "teams":
                raise MissingCredentialError("TEAMS_WEBHOOK_URL is not set")
            return MagicMock()

        source = MagicMock()
        module = "src.dailyscout.pipeline"
        with (
            patch(f"{module}.load_config", return_value={**h.config, **ELSEWHERE}),
            patch(f"{module}.create_source", return_value=source),
            patch(f"{module}.create_llm", return_value=FakeLLM()),
            patch(f"{module}.create_delivery", side_effect=create),
            patch(f"{module}.create_store", return_value=SQLiteArticleStore(h.path)),
        ):
            from src.dailyscout.pipeline import main

            assert main() == 1
        source.fetch.assert_not_called()
        assert "alerts.delivery_platform: TEAMS_WEBHOOK_URL is not set" in caplog.text

    def test_an_adapter_that_cannot_show_impacts_is_refused(self, h, caplog) -> None:
        class Old(DeliveryAdapter):
            def format_message(self, articles):
                return articles

            def deliver(self, message):
                return True

        assert h.run([_article(1)], alerts_to=Old(), **ELSEWHERE) == 1
        h.source.fetch.assert_not_called()
        assert "Old cannot show impacts" in caplog.text

    def test_neither_is_needed_when_nothing_could_be_sent(self, h) -> None:
        """Without stakes, or with a limit of 0, the platform is never built."""
        for config in ({"stakes": []}, {"alerts": {**ELSEWHERE["alerts"], "max_per_day": 0}}):
            assert h.run([_article(1)], alerts_to=None, **{**ELSEWHERE, **config}) == 0


class TestPreview:
    def test_it_prints_what_would_be_sent_and_what_would_wait(self, h, capsys) -> None:
        """@AC-alert-10"""

        def judge(arts):
            return [_direct(a) for a in arts[:2]] + [_direct(arts[2], level="possible")]

        before = h.read("told_since", ALWAYS[0])
        articles = [_article(n, score=9 - n) for n in (1, 2, 3)]
        code = h.run(articles, judge, dry_run=True, alerts={"max_per_day": 1})
        assert code == 0
        out = capsys.readouterr().out
        assert (
            "[dry-run] 1 direct impact(s) would be sent now, as an alert to slack.\n"
            "  Clinic app: By Story 1\n"
            "  1 more would wait: at most 1 in 24 hours.\n"
            "[dry-run] 2 impact(s) would wait for the next digest.\n"
        ) in out
        h.delivery.deliver.assert_not_called()
        assert h.impacts() == [] and h.read("told_since", ALWAYS[0]) == before

    def test_with_a_digest_due_at_the_same_place(self, h, capsys) -> None:
        h.run([_article(1)], dry_run=True, delivery_schedule="daily")
        out = capsys.readouterr().out
        assert "as an alert" not in out
        assert "[dry-run] 1 impact(s) would open the digest." in out

    def test_with_alerts_sent_elsewhere(self, h, capsys) -> None:
        """Its article is not listed as a story of the digest either."""
        config = {**ELSEWHERE, "delivery_schedule": "daily"}
        h.run([_article(1), _article(2, marks=())], dry_run=True, **config)
        out = capsys.readouterr().out
        assert "1 direct impact(s) would be sent now, as an alert to teams." in out
        assert "[dry-run] 0 impact(s) would open the digest." in out
        assert "[dry-run] 1 articles passed filtering:\n  [Tech] Story 2" in out

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""What each source says of what it asked (ADR-0036, TASK-120, @AC-coverage-2)."""

import json
import logging
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from types import SimpleNamespace
from unittest.mock import patch

import pytest
import requests

import src.dailyscout.sources.papers as papers_module
from src.dailyscout.models import NewsArticle, SourceCheck
from src.dailyscout.sources.base import SourceAdapter, source_checks
from src.dailyscout.sources.combined import CombinedSource
from src.dailyscout.sources.hackernews import HackerNewsSource
from src.dailyscout.sources.papers import PapersSource
from src.dailyscout.sources.rss import RSSSource
from tests.test_sources_papers import DISCIPLINES, FakeClock, FakeSession
from tests.test_x_source import ACME, JANE, FakeX, _fetch, _post


def _item(title: str, hours_ago: float) -> str:
    when = datetime.now(timezone.utc) - timedelta(hours=hours_ago)
    return (
        f"<item><title>{title}</title><link>https://e.com/{title}</link>"
        f"<pubDate>{format_datetime(when)}</pubDate></item>"
    )


def _feed(*items: str) -> bytes:
    body = "".join(items)
    return f'<rss version="2.0"><channel><title>F</title>{body}</channel></rss>'.encode()


ANSWERS = {
    "good": _feed(_item("new", 1), _item("newer", 0.5)),
    "old": _feed(_item("stale", 100)),
    "empty": _feed(),
    "page": b"<!doctype html><html><body><h1>We have moved</h1></body></html>",
}


def _get(url, **_):
    key = url.rsplit("/", 1)[1]
    if key == "down":
        raise requests.ConnectionError(f"cannot reach {url}?token=secret")
    response = SimpleNamespace(content=ANSWERS[key], headers={}, url=url)
    response.raise_for_status = lambda: None
    return response


def _rss(tmp_path, *feeds: str) -> tuple[RSSSource, list[NewsArticle]]:
    listed = [{"name": f, "url": f"https://feeds.example/{f}"} for f in feeds]
    path = tmp_path / "feeds.json"
    path.write_text(json.dumps({"EMEA": listed}))
    source = RSSSource(str(path))
    with patch("src.dailyscout.sources.rss.requests.get", side_effect=_get):
        return source, source.fetch({"hours_back": 24})


class TestFeeds:
    def test_each_feed_says_whether_it_answered(self, tmp_path) -> None:
        """@AC-coverage-2: nothing new is an answer; a page that is no feed is not."""
        source, articles = _rss(tmp_path, "good", "old", "empty", "page", "down")
        assert [a.title for a in articles] == ["new", "newer"]
        assert [(c.name, c.answered, c.articles) for c in source.checks()] == [
            ("good", True, 2),
            ("old", True, 0),
            ("empty", False, 0),
            ("page", False, 0),
            ("down", False, 0),
        ]

    def test_the_reason_holds_no_address(self, tmp_path) -> None:
        """A feed's address can be a secret, such as a paid newsletter's."""
        source, _ = _rss(tmp_path, "down")
        [check] = source.checks()
        assert check.problem == "ConnectionError"

    def test_a_feed_without_entries_is_logged(self, tmp_path, caplog) -> None:
        with caplog.at_level(logging.WARNING):
            _rss(tmp_path, "page")
        assert "page: no entries; it may no longer be a feed" in caplog.text

    def test_only_the_last_fetch_counts(self, tmp_path) -> None:
        source, _ = _rss(tmp_path, "good", "down")
        with patch("src.dailyscout.sources.rss.requests.get", side_effect=_get):
            source.fetch({"hours_back": 24})
        assert len(source.checks()) == 2


class TestHackerNews:
    def _checks(self, **answer) -> list[SourceCheck]:
        source = HackerNewsSource()
        with patch("src.dailyscout.sources.hackernews._search", **answer):
            source.fetch({})
        return source.checks()

    def test_one_check_for_the_search(self) -> None:
        hits = [{"objectID": "1", "title": "T", "points": 200}]
        assert self._checks(return_value=hits) == [SourceCheck("Hacker News", True, 1)]
        assert self._checks(return_value=[]) == [SourceCheck("Hacker News", True, 0)]

    def test_a_failure(self) -> None:
        failed = SourceCheck("Hacker News", False, 0, "ValueError")
        assert self._checks(side_effect=ValueError("no hits")) == [failed]


class TestX:
    def test_one_per_account(self) -> None:
        fake = FakeX({"111": [[_post(1)]]})
        source, _ = _fetch(fake, {"accounts": [ACME, JANE]})
        assert source.checks() == [
            SourceCheck("X · @acme", True, 1),
            SourceCheck("X · @jane", True, 0),
        ]

    def test_a_refused_request_ends_them_all(self) -> None:
        source, _ = _fetch(FakeX({}, status=429), {"accounts": [ACME, JANE]})
        assert [(c.name, c.answered) for c in source.checks()] == [
            ("X · @acme", False),
            ("X · @jane", False),
        ]
        assert source.checks()[0].problem.startswith("HTTP 429")

    def test_an_account_not_read_for_lack_of_budget_did_not_answer(self) -> None:
        fake = FakeX({"111": [[_post(n) for n in range(5)]]})
        x = {"accounts": [ACME, JANE], "max_posts_per_run": 5}
        source, _ = _fetch(fake, x)
        assert [(c.answered, c.problem) for c in source.checks()] == [
            (True, ""),
            (False, "not read: the bound was reached"),
        ]
        source, _ = _fetch(fake, x, budget=0.0, prices={"post_read": 0.005})
        assert {c.problem for c in source.checks()} == {"not read: the budget was reached"}


class TestPapers:
    @pytest.fixture()
    def source(self, monkeypatch) -> PapersSource:
        monkeypatch.setattr(papers_module, "load_disciplines", lambda: dict(DISCIPLINES))
        clock = FakeClock()
        adapter = PapersSource(clock=clock, sleep=clock.sleep)
        adapter._session = FakeSession(failing={"10.26434"})
        return adapter

    def test_one_per_catalog_with_what_it_gave(self, source) -> None:
        papers = {"disciplines": ["chemistry"], "max_per_run": 1}
        articles = source.fetch({"papers": papers, "hours_back": 24})
        assert [a.source for a in articles] == ["arXiv"]
        assert source.checks() == [
            SourceCheck("ChemRxiv", False, 0, "HTTP 503"),
            SourceCheck("arXiv", True, 1),
        ]


class _Silent(SourceAdapter):
    """A source written before checks()."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error

    def fetch(self, config):
        if self.error:
            raise self.error
        return [NewsArticle("T", "https://e.com/t", "", "", "S", "")]


class _Broken(_Silent):
    def checks(self):
        raise RuntimeError("oops")


class TestOthers:
    def test_a_source_that_does_not_say_counts_as_one(self) -> None:
        source = _Silent()
        checks = source_checks("lobsters", source, source.fetch({}))
        assert checks == [SourceCheck("lobsters", True, 1)]
        with pytest.raises(NotImplementedError, match="_Silent does not report checks"):
            source.checks()

    def test_a_report_that_fails_does_not_cost_the_articles(self, caplog) -> None:
        source = _Broken()
        checks = source_checks("mine", source, source.fetch({}))
        assert checks == [SourceCheck("mine", True, 1)]
        assert "could not say what answered: oops" in caplog.text

    def test_a_combined_source_joins_its_parts(self, tmp_path) -> None:
        rss, _ = _rss(tmp_path, "good", "down")
        combined = CombinedSource(
            [
                ("rss", rss),
                ("lobsters", _Silent()),
                ("mine", _Silent(OSError("https://secret"))),
            ]
        )
        with patch("src.dailyscout.sources.rss.requests.get", side_effect=_get):
            articles = combined.fetch({"hours_back": 24})
        assert len(articles) == 3
        assert combined.checks() == [
            SourceCheck("good", True, 2),
            SourceCheck("down", False, 0, "ConnectionError"),
            SourceCheck("lobsters", True, 1),
            SourceCheck("mine", False, 0, "OSError"),
        ]

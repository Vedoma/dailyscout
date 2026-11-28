# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for the Hacker News source adapter (TASK-026, ADR-0014).

Every request is mocked; the autouse network guard in conftest.py fails any
test that would reach the real API.
"""

import logging
import threading
import time
from unittest.mock import MagicMock, patch

import pytest
import requests

from src.dailyscout.plugins import create_source
from src.dailyscout.sources import hackernews
from src.dailyscout.sources.hackernews import HackerNewsSource

CONFIG = {"hours_back": 24, "hn_min_points": 100, "hn_max_stories": 30}


def _hit(object_id, points, url="https://example.com/{id}", **extra):
    hit = {
        "objectID": str(object_id),
        "title": f"Story {object_id}",
        "url": url.format(id=object_id) if url else None,
        "points": points,
        "num_comments": 7,
        "created_at": "2026-11-28T09:00:00Z",
        "story_text": None,
    }
    hit.update(extra)
    return hit


def _response(hits):
    response = MagicMock()
    response.json.return_value = {"hits": hits}
    return response


@pytest.fixture
def api():
    """The mocked ``requests.get``; set ``api.return_value`` per test."""
    with patch.object(hackernews.requests, "get") as get:
        get.return_value = _response([])
        yield get


def _fetch(api, hits, **config):
    api.return_value = _response(hits)
    return HackerNewsSource().fetch({**CONFIG, **config})


class TestRegistration:
    def test_selected_by_name_without_credentials(self):
        assert isinstance(create_source({"source": "hackernews"}), HackerNewsSource)


class TestRequest:
    """@AC-hn-1, @AC-hn-2: the window, threshold and cap go to the server."""

    def test_asks_for_stories_in_the_window_above_the_threshold(self, api):
        before = int(time.time())
        _fetch(api, [], hours_back=6, hn_min_points=250, hn_max_stories=12)
        url = api.call_args.args[0]
        params = api.call_args.kwargs["params"]
        assert url == "https://hn.algolia.com/api/v1/search"
        assert params["tags"] == "story"
        assert params["hitsPerPage"] == 12
        created, points = params["numericFilters"].split(",")
        assert points == "points>=250"
        since = int(created.removeprefix("created_at_i>"))
        assert before - 6 * 3600 - 1 <= since <= int(time.time()) - 6 * 3600

    def test_defaults_apply_when_the_keys_are_absent(self, api):
        HackerNewsSource().fetch({})
        params = api.call_args.kwargs["params"]
        assert params["hitsPerPage"] == 30
        assert params["numericFilters"].endswith("points>=100")

    def test_every_socket_operation_has_a_timeout(self, api):
        _fetch(api, [])
        assert (
            api.call_args.kwargs["timeout"] == hackernews.SOCKET_TIMEOUT_SECONDS == 10
        )


class TestSelection:
    def test_most_popular_first(self, api):
        articles = _fetch(api, [_hit(1, 120), _hit(2, 900), _hit(3, 300)])
        assert [a.link for a in articles] == [
            "https://example.com/2",
            "https://example.com/3",
            "https://example.com/1",
        ]

    def test_never_more_than_the_configured_number(self, api):
        articles = _fetch(api, [_hit(i, 100 + i) for i in range(10)], hn_max_stories=3)
        assert [a.title for a in articles] == ["Story 9", "Story 8", "Story 7"]

    def test_stories_sharing_a_url_appear_once(self, api):
        same = "https://example.com/same"
        articles = _fetch(api, [_hit(1, 500, url=same), _hit(2, 200, url=same)])
        assert [a.title for a in articles] == ["Story 1"]


class TestMapping:
    def test_a_linked_story_links_to_its_page(self, api):
        (article,) = _fetch(api, [_hit(1, 150)])
        assert article.link == "https://example.com/1"
        assert article.source == "Hacker News"
        assert article.region == "Global"
        assert article.published == "2026-11-28T09:00:00Z"

    def test_a_text_post_links_to_its_discussion(self, api):
        """@AC-hn-3 and C12: no article is link-less."""
        (article,) = _fetch(api, [_hit(42, 150, url=None, title="Ask HN: Anything?")])
        assert article.link == "https://news.ycombinator.com/item?id=42"

    def test_the_model_is_told_points_and_comments(self, api):
        """@AC-hn-4."""
        (article,) = _fetch(api, [_hit(1, 321, num_comments=45)])
        assert article.description == "321 points and 45 comments on Hacker News."

    def test_a_text_posts_own_text_follows_stripped(self, api):
        hit = _hit(
            1, 150, url=None, story_text="<p>Is anyone <i>else</i> seeing this?</p>"
        )
        (article,) = _fetch(api, [hit])
        assert article.description == (
            "150 points and 7 comments on Hacker News. Is anyone else seeing this?"
        )

    def test_the_description_is_capped_like_rss(self, api):
        (article,) = _fetch(api, [_hit(1, 150, story_text="x" * 2000)])
        assert len(article.description) == 500


class TestFailure:
    """@AC-hn-5: logged at ERROR naming Hacker News; no articles; no crash."""

    @pytest.mark.parametrize(
        "error",
        [
            requests.ConnectionError("refused"),
            requests.Timeout("read timed out"),
            requests.HTTPError("503 Server Error"),
            ValueError("Expecting value"),
        ],
    )
    def test_a_failed_request_yields_nothing_and_is_logged(self, api, caplog, error):
        api.side_effect = error
        with caplog.at_level(logging.ERROR):
            assert HackerNewsSource().fetch(CONFIG) == []
        assert "Could not fetch Hacker News" in caplog.text

    def test_an_http_error_status_is_a_failure(self, api, caplog):
        api.return_value.raise_for_status.side_effect = requests.HTTPError("500")
        with caplog.at_level(logging.ERROR):
            assert HackerNewsSource().fetch(CONFIG) == []
        assert "Could not fetch Hacker News: 500" in caplog.text

    @pytest.mark.parametrize("body", [{}, {"hits": "nope"}, [1, 2]])
    def test_an_unexpected_response_shape_is_a_failure(self, api, caplog, body):
        api.return_value.json.return_value = body
        with caplog.at_level(logging.ERROR):
            assert HackerNewsSource().fetch(CONFIG) == []
        assert "Could not fetch Hacker News" in caplog.text

    def test_a_stalled_request_is_abandoned_at_the_deadline(self, monkeypatch, caplog):
        """NFR-001: the whole request is bounded, not only each socket read."""
        release = threading.Event()
        monkeypatch.setattr(hackernews, "DEADLINE_SECONDS", 0.05)
        monkeypatch.setattr(hackernews, "_search", lambda *a: release.wait(5))
        try:
            with caplog.at_level(logging.ERROR):
                assert HackerNewsSource().fetch(CONFIG) == []
            assert "no complete response within 0.05s" in caplog.text
        finally:
            release.set()

    def test_the_overall_deadline_is_30_seconds(self):
        assert hackernews.DEADLINE_SECONDS == 30

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""X as a source (TASK-081, ADR-0028; @AC-x-1, -2, -4, -5, -7, -9).

The X API is replaced by a recorder that answers like API v2 and keeps every
request, so what is asked, and what is paid for, is asserted.
"""

import logging
from unittest.mock import patch

import pytest

from src.dailyscout.plugins import MissingCredentialError, create_source
from src.dailyscout.sources.combined import CombinedSource
from src.dailyscout.sources.x import XSource

ACME = {"username": "acme", "id": "111"}
JANE = {"username": "jane", "id": "222"}


def _post(n: int, text: str | None = None, note: str | None = None) -> dict:
    post = {"id": str(1000 + n), "text": text or f"Post {n} about payments", "created_at": "2026-12-04T08:00:00.000Z"}
    if note:
        post["note_tweet"] = {"text": note}
    return post


class Response:
    def __init__(self, status=200, body=None):
        self.status_code, self._body = status, body

    def json(self):
        if self._body is None:
            raise ValueError("not json")
        return self._body


class FakeX:
    """Pages of posts per user id; records each request."""

    def __init__(self, pages: dict[str, list[list[dict]]], status: int = 200):
        self.pages, self.status = pages, status
        self.requests: list[tuple[str, dict, dict]] = []

    def get(self, url, params, headers, timeout):
        self.requests.append((url, dict(params), headers))
        if self.status != 200:
            return Response(self.status, {"title": "Too Many Requests"})
        user = url.rsplit("/users/", 1)[1].split("/")[0]
        pages = self.pages.get(user, [[]])
        index = int(params.get("pagination_token", "0"))
        posts = pages[index][: params["max_results"]]
        meta = {"result_count": len(posts)}
        if index + 1 < len(pages):
            meta["next_token"] = str(index + 1)
        return Response(200, {"data": posts, "meta": meta} if posts else {"meta": meta})


def _fetch(fake: FakeX, x: dict, budget=None, prices=None, **config):
    source = XSource(token="secret-token")
    source.set_budget(budget, prices or {})
    with patch("src.dailyscout.sources.x.requests.get", side_effect=fake.get):
        articles = source.fetch({"x": x, "hours_back": 24, **config})
    return source, articles


class TestPosts:
    def test_followed_accounts_posts_become_articles(self) -> None:
        """@AC-x-1."""
        long = "First line here\n\n" + "word " * 100
        fake = FakeX({"111": [[_post(1), _post(2, text="short", note=long)]]})

        source, articles = _fetch(fake, {"accounts": [ACME]})

        first, second = articles
        assert first.link == "https://x.com/acme/status/1001"
        assert first.source == "X · @acme" and first.region == "X"
        assert first.title == "Post 1 about payments" and first.text == "Post 1 about payments"
        assert first.published == "2026-12-04T08:00:00.000Z"
        assert second.text == long and second.title == "First line here"
        assert source.usage() == {"post_read": 2}

    def test_the_request_asks_for_the_window_with_the_token(self) -> None:
        fake = FakeX({"111": [[_post(1)]]})

        _fetch(fake, {"accounts": [ACME]})

        url, params, headers = fake.requests[0]
        assert url == "https://api.x.com/2/users/111/tweets"
        assert params["start_time"].endswith("Z") and params["tweet.fields"] == "created_at,note_tweet"
        assert headers["Authorization"] == "Bearer secret-token"

    def test_replies_and_reposts_are_left_out_by_default(self) -> None:
        """@AC-x-2."""
        fake = FakeX({"111": [[_post(1)]]})

        _fetch(fake, {"accounts": [ACME]})
        _fetch(fake, {"accounts": [ACME], "include_replies": True})
        _fetch(fake, {"accounts": [ACME], "include_replies": True, "include_reposts": True})

        assert fake.requests[0][1]["exclude"] == "replies,retweets"
        assert fake.requests[1][1]["exclude"] == "retweets"
        assert "exclude" not in fake.requests[2][1]

    def test_long_titles_are_cut_at_a_word(self) -> None:
        fake = FakeX({"111": [[_post(1, text="word " * 60)]]})

        _, [article] = _fetch(fake, {"accounts": [ACME]})

        assert len(article.title) <= 120 and article.title.endswith("…")

    def test_text_is_capped(self) -> None:
        fake = FakeX({"111": [[_post(1, note="x" * 9000)]]})

        _, [article] = _fetch(fake, {"accounts": [ACME]}, article_text_max_chars=600)

        assert len(article.text) == 600 and len(article.description) == 500


class TestBounds:
    def test_pages_are_followed_within_the_per_run_bound(self) -> None:
        """@AC-x-5."""
        pages = [[_post(n) for n in range(i * 10, i * 10 + 10)] for i in range(5)]
        fake = FakeX({"111": pages})

        source, articles = _fetch(fake, {"accounts": [ACME], "max_posts_per_run": 25})

        assert len(articles) == 25 and source.usage() == {"post_read": 25}
        assert [r[1]["max_results"] for r in fake.requests] == [25, 15, 5]

    def test_the_budget_stops_reading_and_says_so(self, caplog) -> None:
        """@AC-x-4: never more posts than the remaining budget pays for."""
        caplog.set_level(logging.WARNING)
        fake = FakeX({"111": [[_post(n) for n in range(100)]], "222": [[_post(n) for n in range(100)]]})

        source, articles = _fetch(fake, {"accounts": [ACME, JANE]}, budget=0.06, prices={"post_read": 0.005})

        assert source.usage() == {"post_read": 12}
        assert len(articles) == 12
        assert "monthly budget allows 12 more post read(s)" in caplog.text
        assert "1 account(s) not read this run" in caplog.text

    def test_a_spent_budget_reads_nothing(self, caplog) -> None:
        fake = FakeX({"111": [[_post(1)]]})

        source, articles = _fetch(fake, {"accounts": [ACME]}, budget=0.0, prices={"post_read": 0.005})

        assert articles == [] and fake.requests == [] and source.usage() == {}
        assert "budget reached" in caplog.text

    @pytest.mark.parametrize("budget", [0.0, 0.004, 0.024, 0.1, 1.0, 7.3])
    def test_the_budget_is_never_exceeded(self, budget) -> None:
        pages = [[_post(n) for n in range(i * 100, i * 100 + 100)] for i in range(3)]
        fake = FakeX({"111": pages, "222": pages})

        source, _ = _fetch(fake, {"accounts": [ACME, JANE], "max_posts_per_run": 1000}, budget=budget, prices={"post_read": 0.005})

        assert source.usage().get("post_read", 0) * 0.005 <= budget + 1e-9

    def test_no_handle_is_ever_looked_up(self) -> None:
        fake = FakeX({"111": [[_post(1)]], "222": [[_post(2)]]})

        _fetch(fake, {"accounts": [ACME, JANE]})

        assert all("/tweets" in url and "/by/username" not in url for url, _, _ in fake.requests)


class TestFailures:
    def test_a_missing_token_is_named(self, monkeypatch) -> None:
        """@AC-x-7."""
        monkeypatch.delenv("X_BEARER_TOKEN", raising=False)

        with pytest.raises(MissingCredentialError, match="X_BEARER_TOKEN"):
            create_source({"source": "x"})

    def test_a_refused_request_ends_x_only(self, caplog) -> None:
        """@AC-x-9."""
        fake = FakeX({}, status=429)

        source, articles = _fetch(fake, {"accounts": [ACME, JANE]})

        assert articles == [] and len(fake.requests) == 1
        assert "X: HTTP 429" in caplog.text and "X's part of this run ends" in caplog.text
        assert "secret-token" not in caplog.text

    def test_the_other_sources_still_arrive(self, monkeypatch) -> None:
        """@AC-x-9, through a combined source."""
        from src.dailyscout.models import NewsArticle
        from src.dailyscout.sources.base import SourceAdapter

        class Feed(SourceAdapter):
            def fetch(self, config):
                return [NewsArticle("Feed story", "https://feed.example/1", "", "", "Feed", "")]

        fake = FakeX({}, status=503)
        combined = CombinedSource([("rss", Feed()), ("x", XSource(token="t"))])
        with patch("src.dailyscout.sources.x.requests.get", side_effect=fake.get):
            articles = combined.fetch({"x": {"accounts": [ACME]}})

        assert [a.title for a in articles] == ["Feed story"]

    def test_no_accounts_reads_nothing(self, caplog) -> None:
        fake = FakeX({})

        _, articles = _fetch(fake, {})

        assert articles == [] and fake.requests == []
        assert "no accounts are configured" in caplog.text

    def test_a_non_json_answer_ends_x(self, caplog) -> None:
        class Broken(FakeX):
            def get(self, url, params, headers, timeout):
                return Response(200, None)

        _, articles = _fetch(Broken({}), {"accounts": [ACME]})

        assert articles == [] and "not JSON" in caplog.text

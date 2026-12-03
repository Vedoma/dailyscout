# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Paid Substack posts with the reader's own login (TASK-072, ADR-0027).

@AC-pub-2 and @AC-pub-3: the preview by default; with SUBSTACK_SID, posts on
*.substack.com read in full, the cookie reaching no other host.
"""

import json
import logging
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from src.dailyscout import article_text
from src.dailyscout.article_text import (
    ArticleTextFetcher,
    add_substack_text,
    is_substack_link,
    missing_extra,
)
from src.dailyscout.cli import cli
from src.dailyscout.models import NewsArticle

SECRET = "s%3Asecret-cookie-value"
BODY = "<html><body><article>" + "<p>The full paid post, all of it. </p>" * 20 + "</article></body></html>"


def _article(link: str, text: str | None = "Preview only.") -> NewsArticle:
    return NewsArticle("Post", link, "", "", "Pub", "", text=text)


class Response:
    def __init__(self, status=200, location=None, body=BODY):
        self.status_code = status
        self.is_redirect = location is not None
        self.headers = {"Content-Type": "text/html; charset=utf-8"}
        if location:
            self.headers["Location"] = location
        self.encoding = "utf-8"
        self._body = body.encode()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def iter_content(self, size):
        yield self._body


@pytest.fixture()
def fetcher(monkeypatch) -> ArticleTextFetcher:
    fetcher = ArticleTextFetcher()
    monkeypatch.setattr(fetcher, "_allowed", lambda parts, url: True)
    return fetcher


class TestLinks:
    @pytest.mark.parametrize(
        ("url", "expected"),
        [
            ("https://acme.substack.com/p/post", True),
            ("https://ACME.Substack.com/p/post", True),
            ("http://acme.substack.com/p/post", False),
            ("https://substack.com/p/post", False),
            ("https://acme.substack.com.evil.example/p", False),
            ("https://evil.example/?u=acme.substack.com", False),
            ("https://newsletter.acme.com/p/post", False),
            ("", False),
        ],
    )
    def test_only_https_substack_subdomains(self, url, expected) -> None:
        assert is_substack_link(url) is expected


class TestWithoutLogin:
    def test_the_preview_is_kept_and_nothing_is_fetched(self, monkeypatch) -> None:
        """@AC-pub-2."""
        monkeypatch.delenv("SUBSTACK_SID", raising=False)
        fetcher = MagicMock()
        article = _article("https://acme.substack.com/p/post")

        add_substack_text([article], {}, fetcher)

        fetcher.text.assert_not_called()
        assert article.text == "Preview only."


class TestWithLogin:
    @pytest.fixture(autouse=True)
    def login(self, monkeypatch):
        monkeypatch.setenv("SUBSTACK_SID", SECRET)

    def test_substack_posts_are_read_in_full_with_the_cookie(self, fetcher, caplog) -> None:
        """@AC-pub-3."""
        caplog.set_level(logging.DEBUG)
        post = _article("https://acme.substack.com/p/post")
        blog = _article("https://blog.example/post")
        with patch("src.dailyscout.article_text.requests.get", return_value=Response()) as get:
            add_substack_text([post, blog], {"article_text_max_chars": 500}, fetcher)

        [call] = get.call_args_list
        assert call.args[0] == "https://acme.substack.com/p/post"
        assert call.kwargs["headers"]["Cookie"] == f"substack.sid={SECRET}"
        assert call.kwargs["allow_redirects"] is False
        assert post.text.startswith("The full paid post")
        assert len(post.text) <= 500
        assert blog.text == "Preview only."
        assert SECRET not in caplog.text

    def test_a_redirect_within_substack_is_followed(self, fetcher) -> None:
        responses = [
            Response(301, location="/p/post-renamed"),
            Response(),
        ]
        with patch("src.dailyscout.article_text.requests.get", side_effect=responses) as get:
            text = fetcher.text("https://acme.substack.com/p/post", substack_cookie=SECRET)

        assert text and text.startswith("The full paid post")
        assert get.call_args_list[1].args[0] == "https://acme.substack.com/p/post-renamed"

    @pytest.mark.parametrize(
        "location",
        ["https://evil.example/steal", "http://acme.substack.com/p/post", "https://substack.com.evil/x"],
    )
    def test_the_cookie_never_follows_a_redirect_elsewhere(self, fetcher, location, caplog) -> None:
        caplog.set_level(logging.INFO)
        with patch(
            "src.dailyscout.article_text.requests.get",
            side_effect=[Response(302, location=location), Response()],
        ) as get:
            text = fetcher.text("https://acme.substack.com/p/post", substack_cookie=SECRET)

        assert text is None
        assert get.call_count == 1
        assert "redirected away from Substack" in caplog.text
        assert SECRET not in caplog.text

    def test_too_many_redirects_are_refused(self, fetcher) -> None:
        loop = [Response(302, location="https://acme.substack.com/p/a")] * 10
        with patch("src.dailyscout.article_text.requests.get", side_effect=loop) as get:
            assert fetcher.text("https://acme.substack.com/p/a", substack_cookie=SECRET) is None

        assert get.call_count == article_text.MAX_REDIRECTS + 1

    def test_the_cookie_is_never_sent_to_another_host(self, fetcher) -> None:
        with patch("src.dailyscout.article_text.requests.get") as get:
            assert fetcher.text("https://blog.example/post", substack_cookie=SECRET) is None

        get.assert_not_called()

    def test_robots_txt_is_still_honoured(self, monkeypatch) -> None:
        fetcher = ArticleTextFetcher()
        monkeypatch.setattr(fetcher, "_allowed", lambda parts, url: False)
        with patch("src.dailyscout.article_text.requests.get") as get:
            assert fetcher.text("https://acme.substack.com/p/x", substack_cookie=SECRET) is None

        get.assert_not_called()

    def test_an_unreadable_page_keeps_the_preview(self, fetcher) -> None:
        post = _article("https://acme.substack.com/p/post")
        with patch("src.dailyscout.article_text.requests.get", return_value=Response(403)):
            add_substack_text([post], {}, fetcher)

        assert post.text == "Preview only."

    def test_without_the_extra_it_is_a_problem(self) -> None:
        with patch("importlib.util.find_spec", return_value=None):
            problem = missing_extra({})

        assert problem and "SUBSTACK_SID is set" in problem and "fulltext" in problem


def test_check_lists_the_optional_login(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SUBSTACK_SID", SECRET)
    path = tmp_path / "config.json"
    path.write_text(json.dumps({}))

    result = CliRunner().invoke(cli, ["check", "--config", str(path)])

    assert "SUBSTACK_SID" in result.output and "[set]" in result.output
    assert SECRET not in result.output


def test_the_pipeline_reads_substack_after_scoring(tmp_path) -> None:
    article = NewsArticle("T", "https://acme.substack.com/p/x", "", "", "S", "", relevance_score=8, category="Tech")
    llm = MagicMock()
    llm.filter_and_categorize.side_effect = lambda arts, cfg: arts
    llm.generate_summaries.side_effect = lambda arts, cfg: arts
    delivery = MagicMock()
    delivery.deliver.return_value = True
    source = MagicMock()
    source.fetch.return_value = [article]
    with (
        patch("src.dailyscout.pipeline.load_config", return_value={"store_path": str(tmp_path / "s.db")}),
        patch("src.dailyscout.pipeline.create_source", return_value=source),
        patch("src.dailyscout.pipeline.create_llm", return_value=llm),
        patch("src.dailyscout.pipeline.create_delivery", return_value=delivery),
        patch("src.dailyscout.pipeline.add_substack_text") as add,
    ):
        from src.dailyscout.pipeline import main

        assert main() == 0

    assert add.call_args.args[0] == [article]

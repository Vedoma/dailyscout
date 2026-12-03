# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for article text for summaries (ADR-0017)."""

import json
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from src.dailyscout import article_text
from src.dailyscout.cli import cli
from src.dailyscout.config import _DEFAULT_CONFIG
from src.dailyscout.config_schema import validate


@pytest.fixture
def extra_missing(monkeypatch):
    """Pretend the fulltext extra is not installed."""
    real = article_text.importlib.util.find_spec
    monkeypatch.setattr(
        article_text.importlib.util,
        "find_spec",
        lambda name, *a: None if name == "trafilatura" else real(name, *a),
    )


class TestSettings:
    """TASK-033: two keys, validated like every other."""

    def test_defaults_are_off_and_4000_characters(self):
        assert _DEFAULT_CONFIG["fetch_article_text"] is False
        assert _DEFAULT_CONFIG["article_text_max_chars"] == 4000

    @pytest.mark.parametrize(
        "config",
        [
            {"fetch_article_text": True},
            {"article_text_max_chars": 500},
            {"article_text_max_chars": 20000},
        ],
    )
    def test_values_in_range_are_valid(self, config):
        assert validate(config) == []

    @pytest.mark.parametrize(
        ("config", "message"),
        [
            ({"fetch_article_text": "yes"}, "fetch_article_text: expected bool"),
            ({"fetch_article_text": 1}, "fetch_article_text: expected bool"),
            ({"article_text_max_chars": 499}, "must be >= 500"),
            ({"article_text_max_chars": 20001}, "must be <= 20000"),
            ({"article_text_max_chars": True}, "boolean"),
        ],
    )
    def test_a_bad_value_is_reported_naming_the_key(self, config, message):
        (problem,) = validate(config)
        assert message in problem


class TestMissingExtra:
    """@AC-fulltext-6: reported before any work; @AC-fulltext-3: off means unchecked."""

    def test_off_never_asks_for_the_extra(self, extra_missing):
        assert article_text.missing_extra({"fetch_article_text": False}) is None
        assert article_text.missing_extra({}) is None

    def test_on_without_the_extra_names_it(self, extra_missing):
        problem = article_text.missing_extra({"fetch_article_text": True})
        assert 'pip install "dailyscout[fulltext]"' in problem
        assert problem.startswith("fetch_article_text:")

    def test_on_with_the_extra_is_fine(self):
        assert article_text.missing_extra({"fetch_article_text": True}) is None

    def test_check_reports_it(self, tmp_path, extra_missing):
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"fetch_article_text": True}))
        result = CliRunner().invoke(cli, ["check", "--config", str(path)])
        assert result.exit_code == 1
        assert "dailyscout[fulltext]" in result.output

    def test_run_refuses_before_any_source_is_built(
        self, tmp_path, extra_missing, caplog
    ):
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"fetch_article_text": True}))
        with patch("src.dailyscout.pipeline.create_source") as create_source:
            from src.dailyscout.pipeline import main

            assert main(config_path=str(path)) == 1
        create_source.assert_not_called()
        assert "dailyscout[fulltext]" in caplog.text


# ---------------------------------------------------------------------------
# TASK-034: the fetcher. Every request is mocked; trafilatura parses for real.
# ---------------------------------------------------------------------------

import logging  # noqa: E402
import threading  # noqa: E402

import requests  # noqa: E402

from src.dailyscout.article_text import ArticleTextFetcher  # noqa: E402

ARTICLE = (
    "<html><head><title>Chip news</title></head><body>"
    "<nav>Home | Subscribe | Sign in</nav><article><h1>New chip doubles speed</h1>"
    "<p>The company announced a chip that doubles inference speed at the same power.</p>"
    "<p>It is built on a three-nanometre process and pairs the cores with faster memory.</p>"
    "<p>Two cloud providers have already committed to deploying it next year.</p>"
    "<p>Analysts said the price, not yet announced, will decide how widely it is adopted.</p>"
    "<p>Shipments start in spring.</p></article><footer>Cookie policy</footer></body></html>"
)


class _Response:
    def __init__(
        self, status=200, body=ARTICLE, content_type="text/html; charset=utf-8"
    ):
        self.status_code = status
        self.headers = {"Content-Type": content_type} if content_type else {}
        self.encoding = "utf-8"
        self._body = body.encode() if isinstance(body, str) else body
        self.text = self._body.decode()

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} Error")

    def iter_content(self, size):
        for i in range(0, len(self._body), size):
            yield self._body[i : i + size]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def web(monkeypatch):
    """Route requests.get by URL; robots.txt answers 404 (allow all) unless set."""
    routes: dict[str, object] = {}
    calls: list[str] = []

    def get(url, **kwargs):
        calls.append(url)
        answer = routes.get(
            url, _Response(404, "") if url.endswith("/robots.txt") else None
        )
        if isinstance(answer, Exception):
            raise answer
        if answer is None:
            raise AssertionError(f"unexpected request to {url}")
        return answer

    monkeypatch.setattr(article_text.requests, "get", get)
    web = type("Web", (), {"routes": routes, "calls": calls})
    return web


URL = "https://news.example/2026/chip"


class TestFetcher:
    def test_a_readable_page_yields_its_main_text(self, web):
        web.routes[URL] = _Response()
        text = ArticleTextFetcher().text(URL)
        assert "doubles inference speed" in text
        assert "Shipments start in spring." in text
        assert "Subscribe" not in text and "Cookie policy" not in text

    def test_robots_is_read_once_per_host(self, web):
        other = "https://news.example/2026/other"
        web.routes[URL] = web.routes[other] = _Response()
        fetcher = ArticleTextFetcher()
        fetcher.text(URL)
        fetcher.text(other)
        assert web.calls.count("https://news.example/robots.txt") == 1

    def test_a_disallowed_page_is_never_requested(self, web, caplog):
        """@AC-fulltext-5."""
        web.routes["https://news.example/robots.txt"] = _Response(
            200, "User-agent: dailyscout\nDisallow: /2026/\n", "text/plain"
        )
        with caplog.at_level(logging.INFO):
            assert ArticleTextFetcher().text(URL) is None
        assert URL not in web.calls
        assert "disallowed by robots.txt" in caplog.text

    def test_rules_for_other_agents_do_not_apply(self, web):
        web.routes["https://news.example/robots.txt"] = _Response(
            200, "User-agent: GPTBot\nDisallow: /\n", "text/plain"
        )
        web.routes[URL] = _Response()
        assert ArticleTextFetcher().text(URL)

    def test_a_forbidden_robots_txt_disallows_everything(self, web):
        web.routes["https://news.example/robots.txt"] = _Response(403, "")
        assert ArticleTextFetcher().text(URL) is None
        assert URL not in web.calls

    def test_an_unreachable_robots_txt_allows(self, web):
        web.routes["https://news.example/robots.txt"] = requests.ConnectionError("down")
        web.routes[URL] = _Response()
        assert ArticleTextFetcher().text(URL)

    @pytest.mark.parametrize(
        ("answer", "reason"),
        [
            (requests.ConnectionError("refused"), "refused"),
            (requests.Timeout("read timed out"), "read timed out"),
            (_Response(500, ""), "500 Error"),
            (_Response(content_type="application/pdf"), "not HTML (application/pdf)"),
            (_Response(content_type=""), "not HTML (no content type)"),
            (_Response(body=b"x" * (2 * 1024 * 1024 + 1)), "larger than 2 MB"),
            (
                _Response(body="<html><body><nav>menu</nav></body></html>"),
                "no readable text",
            ),
        ],
    )
    def test_an_unreadable_page_yields_nothing_and_says_why(
        self, web, caplog, answer, reason
    ):
        """@AC-fulltext-4: never raises; the article keeps its description."""
        web.routes[URL] = answer
        with caplog.at_level(logging.INFO):
            assert ArticleTextFetcher().text(URL) is None
        assert reason in caplog.text

    @pytest.mark.parametrize(
        "link", ["", "ftp://files.example/a", "mailto:a@b.c", "/relative"]
    )
    def test_a_non_http_link_is_not_requested(self, web, link):
        assert ArticleTextFetcher().text(link) is None
        assert web.calls == []

    def test_a_stalled_page_is_abandoned_at_the_deadline(
        self, monkeypatch, web, caplog
    ):
        """NFR-001: the whole page is bounded, not only each socket read."""
        release = threading.Event()
        monkeypatch.setattr(article_text, "PAGE_DEADLINE_SECONDS", 0.05)
        monkeypatch.setattr(
            ArticleTextFetcher, "_download", lambda self, url, cookie=None: release.wait(5)
        )
        try:
            with caplog.at_level(logging.INFO):
                assert ArticleTextFetcher().text(URL) is None
            assert "no complete response within 0.05s" in caplog.text
        finally:
            release.set()

    def test_bounds_are_10_seconds_per_operation_and_30_per_page(self):
        assert article_text.SOCKET_TIMEOUT_SECONDS == 10
        assert article_text.PAGE_DEADLINE_SECONDS == 30

    def test_an_extractor_crash_yields_nothing(self, web, monkeypatch, caplog):
        import trafilatura

        web.routes[URL] = _Response()
        monkeypatch.setattr(trafilatura, "extract", lambda *a, **k: 1 / 0)
        with caplog.at_level(logging.INFO):
            assert ArticleTextFetcher().text(URL) is None
        assert "extraction failed" in caplog.text

    def test_a_scrap_of_text_is_not_an_article(self, web):
        """A paywall stub or a lone menu extracts to a few words; the teaser is better."""
        web.routes[URL] = _Response(
            body="<html><body><p>Subscribe to keep reading.</p></body></html>"
        )
        assert ArticleTextFetcher().text(URL) is None
        assert article_text.MIN_TEXT_CHARS == 200


# ---------------------------------------------------------------------------
# TASK-035: the step after filtering, and the summarising prompt.
# ---------------------------------------------------------------------------

from unittest.mock import MagicMock  # noqa: E402

from src.dailyscout.article_text import add_article_text  # noqa: E402
from src.dailyscout.llm._shared import format_articles_for_summarizing  # noqa: E402
from src.dailyscout.models import NewsArticle  # noqa: E402


def _article(link="https://a.example/1", text=None):
    return NewsArticle(
        title="Title",
        link=link,
        description="Teaser.",
        published="",
        source="Feed",
        region="Global",
        text=text,
    )


class _Pages:
    def __init__(self, pages):
        self.pages = pages
        self.asked: list[str] = []

    def text(self, url):
        self.asked.append(url)
        return self.pages.get(url)


class TestAddArticleText:
    def test_each_readable_page_sets_text_capped(self):
        a, b = _article("https://a/1"), _article("https://b/2")
        pages = _Pages({"https://a/1": "x" * 5000})
        add_article_text([a, b], {"article_text_max_chars": 1200}, pages)
        assert a.text == "x" * 1200
        assert b.text is None
        assert pages.asked == ["https://a/1", "https://b/2"]

    def test_the_default_cap_is_4000(self):
        a = _article()
        add_article_text([a], {}, _Pages({a.link: "y" * 9000}))
        assert len(a.text) == 4000

    def test_it_says_how_many_got_their_text(self, caplog):
        a, b = _article("https://a/1"), _article("https://b/2")
        with caplog.at_level(logging.INFO):
            add_article_text([a, b], {}, _Pages({"https://a/1": "z" * 300}))
        assert "Article text: read for 1 of 2 article(s)" in caplog.text


class TestSummarisingPrompt:
    def test_without_text_the_prompt_has_no_text_field(self):
        """@AC-fulltext-3: no text field unless a page was read.

        (The element framing itself is ADR-0019's.)"""
        assert format_articles_for_summarizing([_article()]) == (
            '<article number="1">\n<title>Title</title>\n<source>Feed</source>\n'
            "<description>Teaser.</description>\n</article>"
        )

    def test_with_text_the_model_is_given_it(self):
        """@AC-fulltext-1."""
        prompt = format_articles_for_summarizing([_article(text="The full story.")])
        assert prompt.endswith(
            "<description>Teaser.</description>\n<text>The full story.</text>\n</article>"
        )


class TestThroughThePipeline:
    """@AC-fulltext-2 and @AC-fulltext-3 at the pipeline seam."""

    def _run(self, config, filtered, dry_run=False):
        llm = MagicMock()
        llm.filter_and_categorize.return_value = filtered
        llm.generate_summaries.side_effect = lambda articles, config: articles
        delivery = MagicMock()
        delivery.deliver.return_value = True
        with (
            patch("src.dailyscout.pipeline.load_config", return_value=config),
            patch("src.dailyscout.pipeline.create_source") as source,
            patch("src.dailyscout.pipeline.create_llm", return_value=llm),
            patch("src.dailyscout.pipeline.create_delivery", return_value=delivery),
            patch("src.dailyscout.pipeline.add_article_text") as add_text,
        ):
            source.return_value.fetch.return_value = [
                _article("https://a/1"),
                _article("https://b/2"),
            ]
            from src.dailyscout.pipeline import main

            result = main(dry_run=dry_run)
        return result, add_text, llm

    def test_on_only_the_survivors_are_fetched_after_filtering(self):
        survivor = _article("https://b/2")
        result, add_text, llm = self._run({"fetch_article_text": True}, [survivor])
        assert result == 0
        (articles, _config), _ = add_text.call_args
        assert articles == [survivor]
        llm.filter_and_categorize.assert_called_once()

    def test_off_nothing_is_fetched(self):
        result, add_text, _ = self._run({}, [_article("https://b/2")])
        assert result == 0
        add_text.assert_not_called()

    def test_a_dry_run_fetches_nothing(self):
        result, add_text, _ = self._run(
            {"fetch_article_text": True}, [_article()], dry_run=True
        )
        assert result == 0
        add_text.assert_not_called()

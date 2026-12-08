# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for RSS source adapter."""

import threading
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
import requests

from src.dailyscout.sources import rss
from src.dailyscout.sources.base import SourceAdapter
from src.dailyscout.sources.rss import RSSSource, _fetch_articles


class ConcreteSource(SourceAdapter):
    """Minimal concrete implementation for ABC instantiation test."""

    def fetch(self, config):
        return []


def test_source_adapter_is_abstract():
    with pytest.raises(TypeError):
        SourceAdapter()  # type: ignore[abstract]


def test_concrete_source_fetch():
    src = ConcreteSource()
    assert src.fetch({}) == []


def _make_entry(title="T", link="http://x.com/1", summary="desc", published_parsed=None):
    e = SimpleNamespace(
        title=title,
        link=link,
        summary=summary,
        published="Wed, 01 Jan 2025 00:00:00 +0000",
        published_parsed=published_parsed,
    )
    e.get = lambda k, default="": getattr(e, k, default)
    return e


def test_fetch_articles_empty_sources():
    result = _fetch_articles({}, hours_back=24, entries_per_feed=10)
    assert result == []


def test_fetch_articles_deduplicates_by_url():
    entry = _make_entry()
    feed = SimpleNamespace(entries=[entry, entry])

    sources = {"global": [{"name": "Test Feed", "url": "http://feed.test/rss"}]}
    with patch("src.dailyscout.sources.rss._parse_feed", return_value=feed):
        result = _fetch_articles(sources, hours_back=24, entries_per_feed=10)

    assert len(result) == 1
    assert result[0].title == "T"
    assert result[0].source == "Test Feed"
    assert result[0].region == "global"


def test_fetch_articles_skips_on_parse_error():
    sources = {"global": [{"name": "Bad Feed", "url": "http://bad.test/rss"}]}
    with patch("src.dailyscout.sources.rss._parse_feed", side_effect=Exception("boom")):
        result = _fetch_articles(sources, hours_back=24, entries_per_feed=10)
    assert result == []


def test_rss_source_fetch_calls_underlying(tmp_path):
    feed_file = tmp_path / "feeds.json"
    feed_file.write_text('{"global": [{"name": "F", "url": "http://f.test/rss"}]}')

    entry = _make_entry()
    mock_feed = SimpleNamespace(entries=[entry])

    src = RSSSource(feed_path=str(feed_file))
    with patch("src.dailyscout.sources.rss._parse_feed", return_value=mock_feed):
        articles = src.fetch({"hours_back": 24, "entries_per_feed": 5})

    assert len(articles) == 1


# ---------------------------------------------------------------------------
# Bounded retrieval (NFR-001): no single feed may hang a run.
# ---------------------------------------------------------------------------

_RSS = (
    b'<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel>'
    b"<title>t</title><item><title>Za\xc5\xbc\xc3\xb3\xc5\x82\xc4\x87</title>"
    b"<link>/stories/1</link><description>d</description></item>"
    b"</channel></rss>"
)


def _response(content=_RSS, status=200, url="https://feeds.example/news/rss"):
    response = requests.Response()
    response.status_code = status
    response._content = content
    response.url = url
    response.headers["Content-Type"] = "application/rss+xml; charset=utf-8"
    return response


class TestDownload:
    def test_every_socket_operation_has_a_timeout(self):
        with patch("src.dailyscout.sources.rss.requests.get", return_value=_response()) as get:
            rss._download("https://feeds.example/news/rss")
        assert get.call_args.kwargs["timeout"] == rss.SOCKET_TIMEOUT_SECONDS

    def test_an_http_error_status_is_a_failure(self):
        with patch("src.dailyscout.sources.rss.requests.get", return_value=_response(status=503)):
            with pytest.raises(requests.HTTPError):
                rss._download("https://feeds.example/news/rss")

    def test_parsed_feed_keeps_encoding_and_resolves_relative_links(self):
        with patch("src.dailyscout.sources.rss.requests.get", return_value=_response()):
            feed = rss._parse_feed("https://feeds.example/news/rss")
        entry = feed.entries[0]
        assert entry.title == "Zażółć"
        assert entry.link == "https://feeds.example/stories/1"


class TestDeadline:
    @pytest.fixture
    def stalled(self, monkeypatch):
        """A download that never completes until the test releases it."""
        release = threading.Event()

        def never_finishes(url):
            release.wait(5)
            return _RSS, {}

        monkeypatch.setattr(rss, "_download", never_finishes)
        monkeypatch.setattr(rss, "FEED_DEADLINE_SECONDS", 0.05)
        yield release
        release.set()

    def test_a_stalled_download_times_out(self, stalled):
        with pytest.raises(TimeoutError):
            rss._parse_feed("https://slow.example/rss")

    def test_an_abandoned_download_cannot_keep_the_process_alive(self, stalled):
        with pytest.raises(TimeoutError):
            rss._parse_feed("https://slow.example/rss")
        worker = next(t for t in threading.enumerate() if t.name == "feed https://slow.example/rss")
        assert worker.daemon

    def test_a_stalled_feed_is_skipped_and_the_others_still_arrive(self, monkeypatch, stalled):
        never_finishes = rss._download

        def download(url):
            if "slow" in url:
                return never_finishes(url)
            return _RSS, {"content-location": url}

        monkeypatch.setattr(rss, "_download", download)
        sources = {
            "R": [
                {"name": "Slow", "url": "https://slow.example/rss"},
                {"name": "Fine", "url": "https://fine.example/rss"},
            ]
        }
        articles = _fetch_articles(sources, hours_back=24, entries_per_feed=10)
        assert [a.source for a in articles] == ["Fine"]

    def test_a_download_error_reaches_the_caller_unchanged(self, monkeypatch):
        def refused(url):
            raise requests.ConnectionError("refused")

        monkeypatch.setattr(rss, "_download", refused)
        with pytest.raises(requests.ConnectionError, match="refused"):
            rss._parse_feed("https://down.example/rss")

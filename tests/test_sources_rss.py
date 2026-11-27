# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for RSS source adapter."""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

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
    with patch("dailyscout.sources.rss.feedparser.parse", return_value=feed):
        result = _fetch_articles(sources, hours_back=24, entries_per_feed=10)

    assert len(result) == 1
    assert result[0].title == "T"
    assert result[0].source == "Test Feed"
    assert result[0].region == "global"


def test_fetch_articles_skips_on_parse_error():
    sources = {"global": [{"name": "Bad Feed", "url": "http://bad.test/rss"}]}
    with patch("dailyscout.sources.rss.feedparser.parse", side_effect=Exception("boom")):
        result = _fetch_articles(sources, hours_back=24, entries_per_feed=10)
    assert result == []


def test_rss_source_fetch_calls_underlying(tmp_path):
    feed_file = tmp_path / "feeds.json"
    feed_file.write_text('{"global": [{"name": "F", "url": "http://f.test/rss"}]}')

    entry = _make_entry()
    mock_feed = SimpleNamespace(entries=[entry])

    src = RSSSource(feed_path=str(feed_file))
    with patch("dailyscout.sources.rss.feedparser.parse", return_value=mock_feed):
        articles = src.fetch({"hours_back": 24, "entries_per_feed": 5})

    assert len(articles) == 1

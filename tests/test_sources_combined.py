# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for combining several sources in one run (TASK-030, ADR-0015)."""

import logging
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.models import NewsArticle
from src.dailyscout.plugins import AdapterNotFoundError, create_source
from src.dailyscout.sources.base import SourceAdapter
from src.dailyscout.sources.combined import CombinedSource
from src.dailyscout.sources.hackernews import HackerNewsSource
from src.dailyscout.sources.rss import RSSSource


def _article(title, link, source="RSS"):
    return NewsArticle(
        title=title,
        link=link,
        description="",
        published="",
        source=source,
        region="Global",
    )


class _Fixed(SourceAdapter):
    def __init__(self, articles=None, error=None):
        self.articles = articles or []
        self.error = error
        self.calls = 0

    def fetch(self, config):
        self.calls += 1
        if self.error:
            raise self.error
        return list(self.articles)


class TestCreateSource:
    def test_a_string_returns_the_single_adapter_as_before(self):
        """@AC-sources-5."""
        assert type(create_source({"source": "rss"})) is RSSSource
        assert type(create_source({})) is RSSSource

    def test_a_list_returns_a_combined_source_in_list_order(self):
        combined = create_source({"source": ["hackernews", "rss"]})
        assert isinstance(combined, CombinedSource)
        assert [(n, type(s)) for n, s in combined._sources] == [
            ("hackernews", HackerNewsSource),
            ("rss", RSSSource),
        ]

    def test_every_name_is_resolved_before_anything_is_fetched(self):
        with pytest.raises(AdapterNotFoundError, match="reddit"):
            create_source({"source": ["rss", "reddit"]})


class TestMerging:
    def test_every_source_contributes_in_list_order(self):
        """@AC-sources-1: one pool, scored together downstream."""
        a, b = _article("A", "https://a"), _article("B", "https://b", "HN")
        merged = CombinedSource([("rss", _Fixed([a])), ("hn", _Fixed([b]))]).fetch({})
        assert merged == [a, b]

    def test_the_same_link_is_kept_once_first_listed_wins(self):
        """@AC-sources-2."""
        first = _article("Headline", "https://same", "RSS")
        second = _article("Different words", "https://same", "HN")
        merged = CombinedSource(
            [("rss", _Fixed([first])), ("hn", _Fixed([second]))]
        ).fetch({})
        assert merged == [first]

    def test_the_same_title_is_kept_once_ignoring_case_and_spacing(self):
        first = _article("Big News Today", "https://press/1", "HN")
        second = _article("  big news today ", "https://other/2", "RSS")
        merged = CombinedSource(
            [("hn", _Fixed([first])), ("rss", _Fixed([second]))]
        ).fetch({})
        assert merged == [first]

    def test_empty_links_are_not_treated_as_one_story(self):
        a, b = _article("One", ""), _article("Two", "")
        merged = CombinedSource([("x", _Fixed([a])), ("y", _Fixed([b]))]).fetch({})
        assert merged == [a, b]

    def test_the_config_reaches_every_source_unchanged(self):
        x, y = MagicMock(spec=SourceAdapter), MagicMock(spec=SourceAdapter)
        x.fetch.return_value = y.fetch.return_value = []
        config = {"hours_back": 6}
        CombinedSource([("x", x), ("y", y)]).fetch(config)
        x.fetch.assert_called_once_with(config)
        y.fetch.assert_called_once_with(config)


class TestFailure:
    def test_a_raising_source_is_logged_and_the_others_still_run(self, caplog):
        """@AC-sources-3."""
        good = _article("Kept", "https://kept")
        after = _Fixed([good])
        with caplog.at_level(logging.ERROR):
            merged = CombinedSource(
                [("hackernews", _Fixed(error=RuntimeError("boom"))), ("rss", after)]
            ).fetch({})
        assert merged == [good]
        assert after.calls == 1
        assert "Source 'hackernews' failed and was skipped: boom" in caplog.text

    def test_nothing_from_any_source_yields_nothing(self):
        """@AC-sources-4: the pipeline then ends as for an empty fetch."""
        merged = CombinedSource(
            [("a", _Fixed()), ("b", _Fixed(error=OSError("down")))]
        ).fetch({})
        assert merged == []


class TestThroughThePipeline:
    def _run(self, rss, hn):
        llm = MagicMock()
        llm.filter_and_categorize.side_effect = lambda articles, config: articles
        with (
            patch(
                "src.dailyscout.pipeline.load_config",
                return_value={"source": ["rss", "hackernews"]},
            ),
            patch.object(RSSSource, "fetch", return_value=rss),
            patch.object(HackerNewsSource, "fetch", return_value=hn),
            patch("src.dailyscout.pipeline.create_llm", return_value=llm),
        ):
            from src.dailyscout.pipeline import main

            return main(dry_run=True), llm

    def test_both_sources_are_scored_as_one_pool(self):
        """@AC-sources-1."""
        rss, hn = (
            _article("From RSS", "https://r"),
            _article("From HN", "https://h", "HN"),
        )
        result, llm = self._run([rss], [hn])
        assert result == 0
        (pool, _config) = llm.filter_and_categorize.call_args.args
        assert pool == [rss, hn]

    def test_no_article_from_any_source_ends_the_run_with_exit_1(self):
        """@AC-sources-4."""
        result, llm = self._run([], [])
        assert result == 1
        llm.filter_and_categorize.assert_not_called()

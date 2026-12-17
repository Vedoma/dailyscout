# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Bundled feed collections (TASK-105, ADR-0033).

@AC-feeds-1: named collections are read, merged by region, each URL once.
@AC-feeds-2: with no choice, nothing changes. @AC-feeds-3: collections and the
reader's own file together. @AC-feeds-4: an unknown name is refused by check.
@AC-feeds-5: every shipped collection is well formed.
"""

import json
from unittest.mock import patch

import pytest

from src.dailyscout import config as config_module
from src.dailyscout.config import feed_collection_names, load_feed_sources
from src.dailyscout.config_schema import validate
from src.dailyscout.sources.rss import RSSSource

A = {"EMEA": [{"name": "A1", "url": "https://a.org/1", "description": "a"}]}
B = {
    "EMEA": [{"name": "Shared", "url": "https://a.org/1", "description": "dup"}],
    "APAC": [{"name": "B1", "url": "https://b.org/1", "description": "b"}],
}


def _fake_bundled(name: str):
    return {
        "default": {
            "US/NORAM": [{"name": "D", "url": "https://d.org", "description": "d"}]
        },
        "a": A,
        "b": B,
    }[name]


class TestReading:
    def test_without_a_choice_the_default_feeds_are_read(self) -> None:
        """@AC-feeds-2."""
        with open("src/dailyscout/feeds/default.json") as f:
            assert load_feed_sources() == json.load(f)

    def test_the_default_collection_is_the_default_feeds(self) -> None:
        assert load_feed_sources(collections=["default"]) == load_feed_sources()

    def test_collections_merge_by_region_in_order_each_url_once(self) -> None:
        """@AC-feeds-1."""
        with patch.object(config_module, "_bundled", side_effect=_fake_bundled):
            merged = load_feed_sources(collections=["a", "b"])
        assert merged == {"EMEA": A["EMEA"], "APAC": B["APAC"]}

    def test_collections_and_the_reader_s_file_are_read_together(
        self, tmp_path
    ) -> None:
        """@AC-feeds-3."""
        own = tmp_path / "feeds.json"
        own.write_text(json.dumps({"Local": [{"name": "L", "url": "https://l.org"}]}))
        with patch.object(config_module, "_bundled", side_effect=_fake_bundled):
            merged = load_feed_sources(str(own), ["a"])
        assert list(merged) == ["EMEA", "Local"]

    def test_the_reader_s_file_alone_reads_as_before(self, tmp_path) -> None:
        own = tmp_path / "feeds.json"
        own.write_text(json.dumps(A))
        assert load_feed_sources(str(own)) == A

    def test_the_rss_source_passes_the_collections(self) -> None:
        with (
            patch(
                "src.dailyscout.sources.rss.load_feed_sources", return_value={}
            ) as load,
            patch("src.dailyscout.sources.rss._fetch_articles", return_value=[]),
        ):
            RSSSource().fetch({"feed_collections": ["default"], "hours_back": 24})
        load.assert_called_once_with(None, ["default"])


class TestCheck:
    """@AC-feeds-4."""

    def test_known_names_pass(self) -> None:
        assert validate({"feed_collections": ["default"]}) == []

    def test_an_unknown_name_is_refused_naming_those_that_exist(self) -> None:
        problems = validate({"feed_collections": ["default", "astrology"]})
        assert problems == [
            "feed_collections: unknown collection 'astrology'. Collections: "
            + ", ".join(feed_collection_names())
        ]

    @pytest.mark.parametrize(
        ("value", "message"),
        [
            ([], "name at least one collection"),
            (["default", "default"], "'default' is listed twice"),
            ([3], "unknown collection 3"),
            ("default", "expected list"),
        ],
    )
    def test_empty_repeated_and_malformed_lists_are_refused(
        self, value, message
    ) -> None:
        assert any(message in p for p in validate({"feed_collections": value}))


@pytest.mark.parametrize("name", feed_collection_names())
def test_every_shipped_collection_is_well_formed(name) -> None:
    """@AC-feeds-5."""
    collection = config_module._bundled(name)
    assert collection, name
    for region, feeds in collection.items():
        assert region.strip() and feeds, (name, region)
        for feed in feeds:
            assert feed["name"].strip() and feed["description"].strip(), feed
            assert feed["url"].startswith("https://"), feed


def test_default_comes_first_in_the_names() -> None:
    assert feed_collection_names()[0] == "default"

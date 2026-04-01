# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for src/dailyscout/config.py."""

import json
import os
import tempfile

import pytest

from src.dailyscout.config import _DEFAULT_CONFIG, load_config, load_feed_sources


class TestLoadConfig:
    def test_returns_defaults_when_no_file(self, tmp_path):
        result = load_config(config_path=str(tmp_path / "nonexistent.json"))
        assert result == _DEFAULT_CONFIG

    def test_merges_user_overrides(self, tmp_path):
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps({"top_n_stories": 5, "hours_back": 12}))
        result = load_config(config_path=str(config_file))
        assert result["top_n_stories"] == 5
        assert result["hours_back"] == 12
        # Non-overridden keys stay as defaults
        assert result["batch_size"] == _DEFAULT_CONFIG["batch_size"]

    def test_does_not_mutate_defaults(self, tmp_path):
        before = _DEFAULT_CONFIG.copy()
        load_config(config_path=str(tmp_path / "nonexistent.json"))
        assert _DEFAULT_CONFIG == before


class TestLoadFeedSources:
    def test_loads_valid_json(self, tmp_path):
        feed_data = {"EMEA": [{"name": "TestFeed", "url": "https://example.com/feed"}]}
        feed_file = tmp_path / "feeds.json"
        feed_file.write_text(json.dumps(feed_data))
        result = load_feed_sources(feed_path=str(feed_file))
        assert result == feed_data

    def test_raises_on_missing_file(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            load_feed_sources(feed_path=str(tmp_path / "nonexistent.json"))

    def test_default_feed_file_exists(self):
        """feeds/default.json must exist and parse correctly."""
        result = load_feed_sources()
        assert isinstance(result, dict)
        assert len(result) > 0
        # Each region value should be a non-empty list of feed dicts
        for region, feeds in result.items():
            assert isinstance(feeds, list)
            assert all("name" in f and "url" in f for f in feeds)

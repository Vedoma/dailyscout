# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for src/dailyscout/config.py."""

import json
import os
import tempfile
from pathlib import Path

import pytest

from src.dailyscout.config import (
    _DEFAULT_CONFIG,
    ConfigError,
    load_config,
    load_feed_sources,
)


class TestLoadConfig:
    def test_returns_defaults_when_no_file(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)  # no config.json here, and none named
        result = load_config()
        assert result == _DEFAULT_CONFIG

    def test_merges_user_overrides(self, tmp_path):
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps({"top_n_stories": 5, "hours_back": 12}))
        result = load_config(config_path=str(config_file))
        assert result["top_n_stories"] == 5
        assert result["hours_back"] == 12
        # Non-overridden keys stay as defaults
        assert result["batch_size"] == _DEFAULT_CONFIG["batch_size"]

    def test_does_not_mutate_defaults(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        before = _DEFAULT_CONFIG.copy()
        load_config()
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
        """The bundled default feed file must exist and parse correctly."""
        result = load_feed_sources()
        assert isinstance(result, dict)
        assert len(result) > 0
        # Each region value should be a non-empty list of feed dicts
        for region, feeds in result.items():
            assert isinstance(feeds, list)
            assert all("name" in f and "url" in f for f in feeds)


class TestPackaging:
    """Regression tests for defects that shipped in v0.4.0.

    Both were invisible from a source checkout and only appeared once the
    package was built: the wheel omitted the feed file (#129) and declared
    version 0.1.0 (#130).
    """

    def test_default_feeds_ship_as_package_data(self):
        """The feed file must resolve through the package, not the source tree.

        Guards #129: resolving relative to the repository layout worked in a
        checkout but produced FileNotFoundError from an installed wheel.
        """
        from importlib import resources

        source = resources.files("dailyscout").joinpath("feeds/default.json")
        assert source.is_file(), "feeds/default.json is not packaged with dailyscout"
        assert json.loads(source.read_text(encoding="utf-8"))

    def test_the_source_archive_is_an_allowlist(self):
        """The sdist names what it ships, so local-only files cannot leak.

        Hatch builds the sdist from everything ``.gitignore`` does not exclude,
        but it does not read ``.git/info/exclude``. A local build therefore
        packed any locally excluded directory with it. An anchored
        allowlist ships the package, its tests and its legal files only.
        """
        import tomllib

        root = Path(__file__).resolve().parents[1]
        project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
        include = project["tool"]["hatch"]["build"]["targets"]["sdist"]["include"]

        assert include, "the sdist must list what it includes"
        for pattern in include:
            assert pattern.startswith("/"), f"{pattern!r} is unanchored and matches at any depth"
            assert not pattern.lstrip("/").startswith("."), f"{pattern!r} ships a hidden path"
            assert (root / pattern.lstrip("/")).exists(), f"{pattern!r} names nothing"
        assert {"/src", "/LICENSE", "/NOTICE"} <= set(include)

    def test_declared_version_matches_package_version(self):
        """Distribution metadata and __version__ must agree.

        Guards #130: pyproject declared 0.1.0 while the project was tagged
        v0.4.0, so a release would have published under the wrong version.
        Skipped when the distribution is not installed (plain source run).
        """
        from importlib import metadata

        import dailyscout

        try:
            installed = metadata.version("dailyscout")
        except metadata.PackageNotFoundError:  # pragma: no cover
            pytest.skip("dailyscout is not installed in this environment")
        assert installed == dailyscout.__version__


class TestDefaultConfigLocation:
    """The default config is read from the working directory.

    It used to be resolved three directories above config.py: the repository
    root in a checkout, but inside the Python installation once installed - so
    `dailyscout init` wrote a config.json that no other command read.
    """

    def test_reads_config_json_from_the_working_directory(self, tmp_path, monkeypatch):
        (tmp_path / "config.json").write_text(json.dumps({"top_n_stories": 3}))
        monkeypatch.chdir(tmp_path)

        assert load_config()["top_n_stories"] == 3

    def test_falls_back_to_defaults_when_the_working_directory_has_none(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.chdir(tmp_path)
        assert load_config() == _DEFAULT_CONFIG

    def test_explicit_path_still_wins(self, tmp_path, monkeypatch):
        (tmp_path / "config.json").write_text(json.dumps({"top_n_stories": 3}))
        other = tmp_path / "other.json"
        other.write_text(json.dumps({"top_n_stories": 7}))
        monkeypatch.chdir(tmp_path)

        assert load_config(str(other))["top_n_stories"] == 7


class TestNamedConfigMustExist:
    """A path the user named is never silently replaced by the defaults (#188)."""

    def test_a_missing_named_file_is_an_error(self, tmp_path):
        missing = str(tmp_path / "confg.json")
        with pytest.raises(ConfigError) as excinfo:
            load_config(missing)
        assert excinfo.value.path == missing
        assert excinfo.value.problems == ["no such file"]

    def test_a_directory_is_not_a_config_file(self, tmp_path):
        with pytest.raises(ConfigError):
            load_config(str(tmp_path))

    def test_no_path_and_no_file_still_yields_the_defaults(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        assert load_config() == _DEFAULT_CONFIG


class TestFeedPathIsChecked:
    """A configured feed_path is checked when the config loads (#190)."""

    def _load(self, tmp_path, **config):
        path = tmp_path / "config.json"
        path.write_text(json.dumps(config))
        return load_config(str(path))

    def test_a_missing_feed_file_is_a_config_error(self, tmp_path):
        with pytest.raises(ConfigError) as excinfo:
            self._load(tmp_path, feed_path=str(tmp_path / "feds.json"))
        assert excinfo.value.problems == [f"feed_path: no such file: {tmp_path / 'feds.json'}"]

    def test_a_feed_file_that_is_not_json_is_a_config_error(self, tmp_path):
        bad = tmp_path / "feeds.json"
        bad.write_text("{not json")
        with pytest.raises(ConfigError) as excinfo:
            self._load(tmp_path, feed_path=str(bad))
        assert "is not a readable JSON file" in excinfo.value.problems[0]

    def test_it_is_reported_alongside_schema_problems(self, tmp_path):
        with pytest.raises(ConfigError) as excinfo:
            self._load(tmp_path, feed_path="feds.json", top_n_stories=0)
        assert len(excinfo.value.problems) == 2

    def test_a_valid_feed_file_loads(self, tmp_path):
        good = tmp_path / "feeds.json"
        good.write_text(json.dumps({"R": [{"name": "F", "url": "https://f.example/rss"}]}))
        assert self._load(tmp_path, feed_path=str(good))["feed_path"] == str(good)

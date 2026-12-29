# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Configuration loading for Daily Scout.

Provides helpers that read JSON configuration and feed-source files,
merging user overrides onto built-in defaults.
"""

import json
import os
from importlib import resources
from typing import Any

from .config_schema import strip_documentation_keys, validate
from .default_models import DEFAULT_MODELS

_DEFAULT_CONFIG: dict[str, Any] = {
    "top_n_stories": 10,
    "hours_back": 24,
    "min_relevance_score": 5,
    "batch_size": 5,
    "entries_per_feed": 20,
    "source": "rss",
    "llm_provider": "claude",
    "model": DEFAULT_MODELS["claude"],
    "retry_max_attempts": 3,
    "store": "sqlite",
    "retention_days": 365,
    "hn_min_points": 100,
    "hn_max_stories": 30,
    "fetch_article_text": False,
    "article_text_max_chars": 4000,
    "kb_min_mentions": 3,
    "kb_max_articles_per_build": 300,
    "kb_scope": "delivered",
    "kb_ask_max_articles": 30,
    "kb_ask_plan": True,
    "delivery_schedule": "daily",
    "delivery_weekday": "monday",
    "delivery_day": 1,
    "delivery_hour": 0,
    "collect_max_per_run": 30,
    "quiet_note": True,
    "youtube_video_analysis": False,
    "youtube_max_videos_per_run": 3,
    "impact_max_per_run": 20,
}


class ConfigError(ValueError):
    """Raised when a configuration file violates the documented contract.

    Carries every problem found rather than only the first, so a user can fix
    them in one pass instead of one run per mistake.
    """

    def __init__(
        self,
        path: str,
        problems: list[str],
        config: dict[str, Any] | None = None,
    ) -> None:
        self.path = path
        self.problems = problems
        # The merged configuration that failed, when there was one, so a caller
        # such as `check` can go on to look for further problems in it.
        self.config = config
        detail = "\n".join(f"  - {p}" for p in problems)
        super().__init__(f"{len(problems)} problem(s) in {path}:\n{detail}")


def load_config(config_path: str | None = None) -> dict[str, Any]:
    """Load config from JSON file, falling back to defaults.

    The resolution order is: explicit *config_path* → ``config.json`` in the
    current working directory → built-in ``_DEFAULT_CONFIG``.  User values are shallow-merged
    onto the defaults so that unspecified keys retain their default values.

    Args:
        config_path: Path to config JSON file.  When ``None``, looks for
            ``config.json`` in the current working directory — where
            ``dailyscout init`` writes it — before falling back to built-in
            defaults.  A path that is given must name an existing file.

    Returns:
        Merged configuration dictionary.

    Raises:
        ConfigError: *config_path* was given but names no file, or the
            configuration fails validation.

    Examples:
        >>> cfg = load_config()                       # uses defaults
        >>> cfg = load_config("my_config.json")       # explicit path
    """
    if config_path is not None and not os.path.isfile(config_path):
        # A path the user named - with --config or $DAILYSCOUT_CONFIG - that
        # is missing is a mistake, not a request for defaults. Falling back
        # silently ran a default digest and let `check` call the typo valid.
        raise ConfigError(config_path, ["no such file"])
    if config_path is None:
        # The working directory, not a path derived from __file__. The old
        # lookup resolved three directories above this module: the repository
        # root in a checkout, but inside the Python installation once the wheel
        # is installed - so `dailyscout init` wrote a config.json that no other
        # command ever read.
        config_path = os.path.join(os.getcwd(), "config.json")
    if os.path.exists(config_path):
        with open(config_path) as f:
            user_config = json.load(f)
        merged = {**_DEFAULT_CONFIG, **strip_documentation_keys(user_config)}
        if "model" not in user_config:
            # The default above is Claude's; another provider has its own.
            provider = str(merged["llm_provider"])
            merged["model"] = DEFAULT_MODELS.get(provider, merged["model"])
        problems = _read_stakes_file(merged)
        problems += validate(merged)
        problems += _feed_file_problems(merged.get("feed_path"))
        if problems:
            raise ConfigError(config_path, problems, merged)
        return merged
    return _DEFAULT_CONFIG.copy()


def _read_stakes_file(config: dict[str, Any]) -> list[str]:
    """Replace a ``stakes`` path by the list in that file (ADR-0034).

    So a configuration can be shared or committed without the reader's stakes,
    and nothing past this point needs to know where they came from.
    """
    path = config.get("stakes")
    if not isinstance(path, str) or not path.strip():
        return []  # absent, a list, or an error validate() reports
    if not os.path.isfile(path):
        return [f"stakes: no such file: {path}"]
    try:
        with open(path, encoding="utf-8") as f:
            stakes = json.load(f)
    except (OSError, ValueError) as exc:
        return [f"stakes: {path} is not a readable JSON file: {exc}"]
    if not isinstance(stakes, list):
        return [f"stakes: {path} must hold a list, got {type(stakes).__name__}"]
    config["stakes"] = stakes
    return []


def _feed_file_problems(feed_path: Any) -> list[str]:
    """Check that a configured ``feed_path`` names a readable JSON file.

    Checked when the configuration loads, not when feeds are fetched, so
    ``dailyscout check`` reports it and ``run`` fails before any adapter is
    built - rather than with a traceback from inside the source.
    """
    if not isinstance(feed_path, str) or not feed_path:
        return []  # absent, or a type error validate() has already reported
    if not os.path.isfile(feed_path):
        return [f"feed_path: no such file: {feed_path}"]
    try:
        with open(feed_path) as f:
            json.load(f)
    except (OSError, ValueError) as exc:
        return [f"feed_path: {feed_path} is not a readable JSON file: {exc}"]
    return []


#: The collection name of the bundled default feeds (ADR-0033).
DEFAULT_COLLECTION = "default"


def feed_collection_names() -> list[str]:
    """The feed collections Daily Scout ships, ``default`` first (ADR-0033)."""
    folder = resources.files("dailyscout").joinpath("feeds/collections")
    if not folder.is_dir():
        return [DEFAULT_COLLECTION]
    names = sorted(
        entry.name.removesuffix(".json")
        for entry in folder.iterdir()
        if entry.name.endswith(".json")
    )
    return [DEFAULT_COLLECTION, *names]


def _bundled(name: str) -> dict[str, list[dict]]:
    path = (
        "feeds/default.json"
        if name == DEFAULT_COLLECTION
        else f"feeds/collections/{name}.json"
    )
    # Read from package data rather than a path relative to the source tree,
    # so this resolves identically for a source checkout, an installed wheel
    # and the container image.
    source = resources.files("dailyscout").joinpath(path)
    feeds: dict[str, list[dict]] = json.loads(source.read_text(encoding="utf-8"))
    return feeds


def load_feed_sources(
    feed_path: str | None = None, collections: list[str] | None = None
) -> dict[str, list[dict]]:
    """Load RSS feed sources: bundled collections, the reader's file, or both.

    Args:
        feed_path: Path to the reader's feed JSON file.
        collections: Names of bundled collections (ADR-0033). With neither,
            the bundled default feeds are read.

    Returns:
        Dictionary mapping region names (e.g. ``"EMEA"``) to lists of feed
        descriptors, each containing ``name``, ``url``, and ``description``.
        Collections are merged by region in the order given, then the reader's
        file; a URL listed more than once is kept once, under its first region.

    Raises:
        FileNotFoundError: If the feed file or a collection does not exist.
        json.JSONDecodeError: If the feed file contains invalid JSON.
    """
    parts: list[dict[str, list[dict]]] = [_bundled(name) for name in collections or []]
    if feed_path is not None:
        with open(feed_path) as f:
            parts.append(json.load(f))
    if not parts:
        return _bundled(DEFAULT_COLLECTION)
    if len(parts) == 1:
        return parts[0]
    merged: dict[str, list[dict]] = {}
    seen: set[str] = set()
    for part in parts:
        for region, feeds in part.items():
            for feed in feeds:
                url = feed.get("url", "")
                if url in seen:
                    continue
                seen.add(url)
                merged.setdefault(region, []).append(feed)
    return merged

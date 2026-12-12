# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The catalog of disciplines Daily Scout ships for research papers (ADR-0030).

``feeds/papers.json`` maps each discipline id to its name and its catalogs. A
catalog is an RSS feed or a Crossref query: a DOI prefix, optionally narrowed by
the record's ``institution`` or by the start of the DOI's suffix (``doi_stem``).

The ids are part of the configuration's public surface (ADR-0018); which
catalogs serve an id is not. The file's format is internal: readers do not
write it, so a malformed file is a defect in Daily Scout, and loading refuses it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from importlib import resources
from typing import Any

CATALOG_FILE = "feeds/papers.json"


@dataclass(frozen=True)
class CrossrefQuery:
    """Crossref ``posted-content`` records under one DOI prefix."""

    prefix: str
    institution: str | None = None
    doi_stem: str | None = None


@dataclass(frozen=True)
class Catalog:
    """One place papers are read from: a feed, or a Crossref query."""

    name: str
    feed: str | None = None
    crossref: CrossrefQuery | None = None


@dataclass(frozen=True)
class Discipline:
    """A discipline the reader can pick, and the catalogs that serve it."""

    id: str
    name: str
    catalogs: tuple[Catalog, ...]


def _text(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where} must be a non-empty string")
    return value


def _optional(query: dict[str, Any], key: str, where: str) -> str | None:
    value = query.get(key)
    return None if value is None else _text(value, f"{where}.crossref.{key}")


def _catalog(raw: Any, where: str) -> Catalog:
    if not isinstance(raw, dict):
        raise ValueError(f"{where} must be an object")
    name = _text(raw.get("name"), f"{where}.name")
    feed, query = raw.get("feed"), raw.get("crossref")
    if (feed is None) == (query is None):
        raise ValueError(f"{where} needs exactly one of 'feed' and 'crossref'")
    if feed is not None:
        return Catalog(name=name, feed=_text(feed, f"{where}.feed"))
    if not isinstance(query, dict) or set(query) - {
        "prefix",
        "institution",
        "doi_stem",
    }:
        raise ValueError(
            f"{where}.crossref takes only prefix, institution and doi_stem"
        )
    return Catalog(
        name=name,
        crossref=CrossrefQuery(
            prefix=_text(query.get("prefix"), f"{where}.crossref.prefix"),
            institution=_optional(query, "institution", where),
            doi_stem=_optional(query, "doi_stem", where),
        ),
    )


def parse_catalog(data: Any) -> dict[str, Discipline]:
    """Validate the catalog file's content and return its disciplines in file order."""
    if not isinstance(data, dict) or not data:
        raise ValueError("the papers catalog must be a non-empty object")
    disciplines: dict[str, Discipline] = {}
    for discipline_id, raw in data.items():
        where = f"papers catalog: {discipline_id!r}"
        if not isinstance(raw, dict):
            raise ValueError(f"{where} must be an object")
        catalogs = raw.get("catalogs")
        if not isinstance(catalogs, list) or not catalogs:
            raise ValueError(f"{where} needs at least one catalog")
        disciplines[discipline_id] = Discipline(
            id=discipline_id,
            name=_text(raw.get("name"), f"{where}.name"),
            catalogs=tuple(
                _catalog(c, f"{where}.catalogs[{i}]") for i, c in enumerate(catalogs)
            ),
        )
    return disciplines


@cache
def _shipped() -> dict[str, Discipline]:
    source = resources.files("dailyscout").joinpath(CATALOG_FILE)
    return parse_catalog(json.loads(source.read_text(encoding="utf-8")))


def load_disciplines() -> dict[str, Discipline]:
    """The disciplines Daily Scout ships, read from package data, in file order."""
    return dict(_shipped())

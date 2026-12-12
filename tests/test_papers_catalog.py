# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The shipped catalog of disciplines for research papers (ADR-0030, TASK-091)."""

from __future__ import annotations

import pytest

from src.dailyscout.sources.papers_catalog import (
    Catalog,
    CrossrefQuery,
    load_disciplines,
    parse_catalog,
)

# ADR-0030's first release. The ids are a public surface (ADR-0018): this list
# may grow, but an id is never removed or renamed in a minor or patch release.
ADR_0030_IDS = [
    "ai",
    "computer-science",
    "mathematics",
    "statistics",
    "physics",
    "astronomy",
    "materials",
    "engineering",
    "economics",
    "biology",
    "medicine",
    "chemistry",
    "earth-sciences",
    "agriculture",
    "psychology",
    "social-sciences",
    "humanities",
    "multidisciplinary",
]


def test_ships_adr_0030_disciplines_in_order():
    assert list(load_disciplines()) == ADR_0030_IDS


def test_every_discipline_has_a_name_and_a_catalog():
    for discipline in load_disciplines().values():
        assert discipline.name.strip()
        assert discipline.catalogs
        for catalog in discipline.catalogs:
            assert catalog.name.strip()
            assert (catalog.feed is None) != (catalog.crossref is None)


def test_feeds_are_https_and_queries_have_a_doi_prefix():
    for discipline in load_disciplines().values():
        for catalog in discipline.catalogs:
            if catalog.feed is not None:
                assert catalog.feed.startswith("https://")
            else:
                assert catalog.crossref.prefix.startswith("10.")


def test_shared_server_is_told_apart_by_institution():
    biology = load_disciplines()["biology"].catalogs[0]
    medicine = load_disciplines()["medicine"].catalogs[0]
    assert biology.crossref == CrossrefQuery(prefix="10.64898", institution="bioRxiv")
    assert medicine.crossref == CrossrefQuery(prefix="10.64898", institution="medRxiv")


def test_a_caller_cannot_change_the_shipped_catalog():
    load_disciplines().pop("ai")
    assert "ai" in load_disciplines()


def test_parses_feed_and_crossref_catalogs():
    parsed = parse_catalog(
        {
            "x": {
                "name": "X",
                "catalogs": [
                    {"name": "A", "feed": "https://a.example/rss"},
                    {"name": "B", "crossref": {"prefix": "10.1", "doi_stem": "b"}},
                ],
            }
        }
    )
    assert parsed["x"].catalogs == (
        Catalog(name="A", feed="https://a.example/rss"),
        Catalog(name="B", crossref=CrossrefQuery(prefix="10.1", doi_stem="b")),
    )


@pytest.mark.parametrize(
    "data, message",
    [
        ({}, "non-empty object"),
        ({"x": {"name": "X", "catalogs": []}}, "at least one catalog"),
        ({"x": {"name": "", "catalogs": [{"name": "A", "feed": "u"}]}}, "name"),
        ({"x": {"name": "X", "catalogs": [{"name": "A"}]}}, "exactly one"),
        (
            {
                "x": {
                    "name": "X",
                    "catalogs": [{"name": "A", "feed": "u", "crossref": {}}],
                }
            },
            "exactly one",
        ),
        (
            {
                "x": {
                    "name": "X",
                    "catalogs": [{"name": "A", "crossref": {"prefix": "10.1", "q": 1}}],
                }
            },
            "takes only",
        ),
        ({"x": {"name": "X", "catalogs": [{"name": "A", "crossref": {}}]}}, "prefix"),
        (
            {
                "x": {
                    "name": "X",
                    "catalogs": [
                        {"name": "A", "crossref": {"prefix": "10.1", "institution": 3}}
                    ],
                }
            },
            "institution",
        ),
    ],
)
def test_refuses_a_malformed_catalog(data, message):
    with pytest.raises(ValueError, match=message):
        parse_catalog(data)

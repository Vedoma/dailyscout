# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The papers bound and each catalog's limits (TASK-094, ADR-0030).

@AC-paper-8: no more than ``max_per_run`` papers, shared by turns between
catalogs, with what was left out in the log. @AC-paper-10: requests within
each catalog's published limit, and the contact address to Crossref only.
The clock is a fake that moves only when slept on, so nothing here waits.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any

import pytest

from src.dailyscout.sources import papers as papers_module
from src.dailyscout.sources.papers import PapersSource
from src.dailyscout.sources.papers_catalog import Catalog, CrossrefQuery, Discipline

from .test_sources_papers import ARXIV_URL, HAL_URL, FakeClock, FakeSession, _record

NOW = datetime.now(timezone.utc)

ARXIV_TWO = "https://rss.arxiv.org/rss/q-bio"


def _crossref(prefix: str, count: int, institution: str | None = None) -> list[dict[str, Any]]:
    extra = {"institution": [{"name": institution}]} if institution else {}
    return [_record(f"{prefix}/p{i}_v1", 1 + i / 10, **extra) for i in range(count)]


class Recorder(FakeSession):
    """Answers Crossref from a table, with headers; keeps each request's headers."""

    def __init__(self, crossref: dict[str, list[dict[str, Any]]], headers=None, status=None, page=2):
        super().__init__()
        self.page = page
        self.crossref = crossref
        self.headers = headers or {}
        self.status = status or {}
        self.sent: list[tuple[str, dict[str, str]]] = []

    def get(self, url: str, params=None, headers=None, timeout=None):
        self.sent.append((url, headers or {}))
        if url in (ARXIV_URL, ARXIV_TWO, HAL_URL):
            return super().get(ARXIV_URL if url == ARXIV_TWO else url, params, headers, timeout)
        self.calls.append((url, dict(params)))
        prefix = params["filter"].split(",")[0].removeprefix("prefix:")
        code = self.status.get(prefix, 200)
        records = self.crossref.get(prefix, [])
        page = int(params["cursor"]) if params["cursor"] != "*" else 0
        size = self.page
        items = records[page * size : page * size + size]
        nxt = str(page + 1) if page * size + size < len(records) else None
        body = {"message": {"items": items, "next-cursor": nxt}}
        return SimpleNamespace(
            status_code=code, json=lambda: body, headers=dict(self.headers)
        )


def _source(monkeypatch, disciplines, session) -> tuple[PapersSource, FakeClock]:
    monkeypatch.setattr(papers_module, "load_disciplines", lambda: disciplines)
    clock = FakeClock()
    adapter = PapersSource(clock=clock, sleep=clock.sleep)
    adapter._session = session
    return adapter, clock


THREE = {
    "a": Discipline("a", "A", (Catalog("Alpha", crossref=CrossrefQuery("10.1")),)),
    "b": Discipline("b", "B", (Catalog("Beta", crossref=CrossrefQuery("10.2")),)),
    "c": Discipline("c", "C", (Catalog("Gamma", crossref=CrossrefQuery("10.3")),)),
}


def _fetch(source: PapersSource, ids, **papers: Any):
    return source.fetch({"papers": {"disciplines": ids, **papers}, "hours_back": 24})


def test_the_bound_is_shared_by_turns_and_the_rest_is_logged(monkeypatch, caplog) -> None:
    """@AC-paper-8."""
    session = Recorder({"10.1": _crossref("10.1", 5), "10.2": _crossref("10.2", 1), "10.3": _crossref("10.3", 4)})
    source, _ = _source(monkeypatch, THREE, session)

    with caplog.at_level(logging.INFO):
        articles = _fetch(source, ["a", "b", "c"], max_per_run=6)

    assert [a.source for a in articles] == ["Alpha", "Beta", "Gamma", "Alpha", "Gamma", "Alpha"]
    # Each catalog's newest come first.
    assert [a.link for a in articles if a.source == "Alpha"] == [
        f"https://doi.org/10.1/p{i}_v1" for i in range(3)
    ]
    assert "Papers: Alpha — 5 read, 3 kept, 2 left out" in caplog.text
    assert "Papers: Gamma — 4 read, 2 kept, 2 left out" in caplog.text
    assert "Papers: 6 kept of 10 read; 4 left out by papers.max_per_run (6)." in caplog.text


@pytest.mark.parametrize("bound", [1, 2, 3, 7, 10, 50])
def test_the_bound_is_never_exceeded(monkeypatch, bound) -> None:
    session = Recorder({"10.1": _crossref("10.1", 5), "10.2": _crossref("10.2", 1), "10.3": _crossref("10.3", 4)})
    source, _ = _source(monkeypatch, THREE, session)

    articles = _fetch(source, ["a", "b", "c"], max_per_run=bound)

    assert len(articles) == min(bound, 10)
    if bound >= 3:
        assert {a.source for a in articles} == {"Alpha", "Beta", "Gamma"}


def test_the_default_bound_is_200(monkeypatch) -> None:
    session = Recorder({"10.1": _crossref("10.1", 250)}, page=200)
    source, _ = _source(monkeypatch, THREE, session)

    assert len(_fetch(source, ["a"])) == 200


def test_a_catalog_stops_being_read_once_it_cannot_contribute(monkeypatch) -> None:
    """Two records a page: a bound of 3 needs two pages, not all ten."""
    session = Recorder({"10.1": _crossref("10.1", 20)})
    source, _ = _source(monkeypatch, THREE, session)

    _fetch(source, ["a"], max_per_run=3)

    assert [params["cursor"] for _, params in session.calls] == ["*", "1"]


def _waits(clock: FakeClock) -> list[float]:
    return [round(s, 3) for s in clock.slept]


def test_crossref_requests_keep_to_the_limit_it_states(monkeypatch) -> None:
    """@AC-paper-10: two a second, as its headers say."""
    headers = {"x-rate-limit-limit": "2", "x-rate-limit-interval": "1s"}
    session = Recorder({"10.1": _crossref("10.1", 6)}, headers=headers)
    source, clock = _source(monkeypatch, THREE, session)

    _fetch(source, ["a"])

    assert len(session.calls) == 3
    assert _waits(clock) == [0.5, 0.5]


@pytest.mark.parametrize(("contact", "spacing"), [(None, 1.0), ("me@example.org", 0.333)])
def test_without_stated_limits_crossref_is_asked_once_a_second(monkeypatch, contact, spacing) -> None:
    """@AC-paper-10: one a second, or three with a contact address (polite pool)."""
    session = Recorder({"10.1": _crossref("10.1", 6)})
    source, clock = _source(monkeypatch, THREE, session)

    papers = {"contact_email": contact} if contact else {}
    _fetch(source, ["a"], **papers)

    assert _waits(clock) == [spacing, spacing]


def test_arxiv_requests_are_three_seconds_apart(monkeypatch) -> None:
    """@AC-paper-10: arXiv's terms ask for no more than one request every three seconds."""
    disciplines = {
        "x": Discipline(
            "x",
            "X",
            (Catalog("arXiv", feed=ARXIV_URL), Catalog("arXiv", feed=ARXIV_TWO)),
        )
    }
    source, clock = _source(monkeypatch, disciplines, Recorder({}))

    _fetch(source, ["x"])

    assert _waits(clock) == [3.0]


def test_different_hosts_do_not_wait_for_each_other(monkeypatch) -> None:
    disciplines = {
        "x": Discipline(
            "x",
            "X",
            (Catalog("arXiv", feed=ARXIV_URL), Catalog("HAL", feed=HAL_URL)),
        )
    }
    source, clock = _source(monkeypatch, disciplines, Recorder({}))

    _fetch(source, ["x"])

    assert clock.slept == []


def test_the_contact_address_reaches_crossref_only(monkeypatch) -> None:
    """@AC-paper-10."""
    disciplines = {
        "x": Discipline(
            "x",
            "X",
            (
                Catalog("arXiv", feed=ARXIV_URL),
                Catalog("Alpha", crossref=CrossrefQuery("10.1")),
                Catalog("HAL", feed=HAL_URL),
            ),
        )
    }
    session = Recorder({"10.1": _crossref("10.1", 3)})
    source, _ = _source(monkeypatch, disciplines, session)

    _fetch(source, ["x"], contact_email="me@example.org")

    for url, headers in session.sent:
        carries = "me@example.org" in str(headers)
        assert carries == url.startswith("https://api.crossref.org/"), url
    crossref_agent = next(h["User-Agent"] for u, h in session.sent if "crossref" in u)
    assert crossref_agent.endswith("(mailto:me@example.org)")


def test_without_a_contact_address_no_mailto_is_sent(monkeypatch) -> None:
    session = Recorder({"10.1": _crossref("10.1", 1)})
    source, _ = _source(monkeypatch, THREE, session)

    _fetch(source, ["a"])

    assert all("mailto" not in h["User-Agent"] for _, h in session.sent)


def test_a_429_stops_that_catalog_and_its_host_waits(monkeypatch, caplog) -> None:
    """@AC-paper-10: a refusal stops the catalog; the next request waits Retry-After."""
    disciplines = {
        "x": Discipline(
            "x",
            "X",
            (
                Catalog("bioRxiv", crossref=CrossrefQuery("10.1", institution="bioRxiv")),
                Catalog("ChemRxiv", crossref=CrossrefQuery("10.2")),
            ),
        )
    }
    session = Recorder(
        {"10.1": _crossref("10.1", 6, "bioRxiv"), "10.2": _crossref("10.2", 1)},
        headers={"Retry-After": "5"},
        status={"10.1": 429},
    )
    source, clock = _source(monkeypatch, disciplines, session)

    with caplog.at_level(logging.ERROR):
        articles = _fetch(source, ["x"])

    assert [params["filter"][:12] for _, params in session.calls] == ["prefix:10.1,", "prefix:10.2,"]
    assert "Papers: bioRxiv failed (HTTP 429, too many requests; stopped for this run)" in caplog.text
    assert [a.source for a in articles] == ["ChemRxiv"]
    assert _waits(clock) == [5.0]


def test_a_retry_after_is_capped(monkeypatch) -> None:
    session = Recorder(
        {"10.1": _crossref("10.1", 1), "10.2": _crossref("10.2", 1)},
        headers={"Retry-After": "86400"},
        status={"10.1": 429},
    )
    source, clock = _source(monkeypatch, THREE, session)

    _fetch(source, ["a", "b"])

    assert _waits(clock) == [60.0]

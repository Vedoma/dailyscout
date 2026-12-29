# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The papers source (TASK-093, ADR-0030), offline against shaped responses.

The feeds and Crossref records below copy the shapes seen live on 2026-12-12:
arXiv's announce types and preamble, HAL's id prefix and ``[...]`` for a
missing abstract, Crossref's JATS abstracts, OSF's version-less twin of every
version, and EGUsphere's supplements.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any

import pytest

from src.dailyscout.plugins import SOURCE_REGISTRY
from src.dailyscout.sources import papers as papers_module
from src.dailyscout.sources.papers import PapersSource
from src.dailyscout.sources.papers_catalog import Catalog, CrossrefQuery, Discipline

NOW = datetime.now(timezone.utc).replace(microsecond=0)


def _rfc822(moment: datetime) -> str:
    return moment.strftime("%a, %d %b %Y %H:%M:%S +0000")


def _iso(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _arxiv_item(number: str, kind: str, listed: datetime) -> str:
    return f"""<item>
      <title>Paper {number}</title>
      <link>https://arxiv.org/abs/{number}</link>
      <description>arXiv:{number}v1 Announce Type: {kind}
Abstract: The abstract of {number}.</description>
      <pubDate>{_rfc822(listed)}</pubDate>
      <arxiv:announce_type>{kind}</arxiv:announce_type>
    </item>"""


def _rss(title: str, items: list[str]) -> bytes:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<rss version="2.0" xmlns:arxiv="http://arxiv.org/schemas/atom"><channel>'
        f"<title>{title}</title>{''.join(items)}</channel></rss>"
    ).encode()


ARXIV = _rss(
    "physics.chem-ph updates on arXiv.org",
    [
        _arxiv_item("2612.00001", "new", NOW - timedelta(hours=3)),
        _arxiv_item("2612.00002", "cross", NOW - timedelta(hours=3)),
        _arxiv_item("2612.00003", "replace", NOW - timedelta(hours=3)),
        _arxiv_item("2612.00004", "replace-cross", NOW - timedelta(hours=3)),
        _arxiv_item("2612.00005", "new", NOW - timedelta(hours=40)),
    ],
)

HAL = _rss(
    "HAL : Dernières publications",
    [
        f"""<item><title>[halshs-0001] Un article</title>
        <description><![CDATA[Un résumé.]]></description>
        <pubDate>{_rfc822(NOW - timedelta(hours=1))}</pubDate>
        <link>https://hal.science/halshs-0001v1</link></item>""",
        f"""<item><title>[hal-0002] Sans résumé</title>
        <description><![CDATA[[...]]]></description>
        <pubDate>{_rfc822(NOW - timedelta(hours=2))}</pubDate>
        <link>https://hal.science/hal-0002v1</link></item>""",
        f"""<item><title>[hal-0003] Une révision</title>
        <description><![CDATA[Révisé.]]></description>
        <pubDate>{_rfc822(NOW - timedelta(hours=2))}</pubDate>
        <link>https://hal.science/hal-0003v2</link></item>""",
    ],
)


def _record(doi: str, hours_ago: float, **extra: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "DOI": doi,
        "title": [f"Title of {doi}"],
        "abstract": f"<jats:title>Abstract</jats:title><jats:p>About {doi}.</jats:p>",
        "created": {"date-time": _iso(NOW - timedelta(hours=hours_ago))},
        "subtype": "preprint",
    }
    record.update(extra)
    return record


CROSSREF = {
    "10.26434": [
        _record("10.26434/chemrxiv.1/v1", 1),
        _record("10.26434/chemrxiv.2/v2", 2),  # a revision
        # Listed late: its own date is a month old, Crossref's creation is new.
        _record("10.26434/chemrxiv.3/v1", 5, posted={"date-parts": [[2026, 11, 1]]}),
        _record("10.26434/chemrxiv.4/v1", 30),  # before the window
    ],
    "10.31234": [
        _record("10.31234/abcde_v1", 1),
        _record("10.31234/abcde", 1),  # OSF's version-less twin of a new paper
        _record("10.31234/osf.io/fghij_v2", 2),
        _record("10.31234/osf.io/fghij", 2),  # ...and of a revision
    ],
    "10.5194": [
        _record("10.5194/egusphere-2026-1", 1, institution=[{"name": "EGUsphere"}]),
        _record(
            "10.5194/egusphere-2026-1-supplement",
            1,
            institution=[{"name": "EGUsphere"}],
            subtype="other",
        ),
        _record("10.5194/essd-2026-9", 1, institution=[{"name": "ESSD Discussions"}]),
    ],
    "10.22541": [
        _record("10.22541/essoar.7/v1", 1, abstract="<jats:p>Abstract. Earth.</jats:p>"),
        _record("10.22541/authorea.8/v1", 1),
    ],
}

ARXIV_URL = "https://rss.arxiv.org/rss/physics.chem-ph"
HAL_URL = "https://api.archives-ouvertes.fr/search/?wt=rss"


class FakeSession:
    """Answers like arXiv, HAL and Crossref; records every request."""

    def __init__(self, failing: set[str] | None = None) -> None:
        self.failing = failing or set()
        self.calls: list[tuple[str, dict[str, Any] | None]] = []

    def get(self, url: str, params=None, headers=None, timeout=None):
        self.calls.append((url, params))
        if any(part in url or part in json.dumps(params) for part in self.failing):
            return SimpleNamespace(status_code=503)
        if url == ARXIV_URL:
            return _feed_response(ARXIV, url)
        if url == HAL_URL:
            return _feed_response(HAL, url)
        prefix = params["filter"].split(",")[0].removeprefix("prefix:")
        body = {"message": {"items": CROSSREF.get(prefix, []), "next-cursor": None}}
        return SimpleNamespace(status_code=200, json=lambda: body)


def _feed_response(content: bytes, url: str) -> SimpleNamespace:
    return SimpleNamespace(
        status_code=200,
        content=content,
        headers={"Content-Type": "application/rss+xml"},
        url=url,
    )


DISCIPLINES = {
    "chemistry": Discipline(
        "chemistry",
        "Chemistry",
        (
            Catalog("ChemRxiv", crossref=CrossrefQuery("10.26434")),
            Catalog("arXiv", feed=ARXIV_URL),
        ),
    ),
    "physics": Discipline("physics", "Physics", (Catalog("arXiv", feed=ARXIV_URL),)),
    "psychology": Discipline(
        "psychology", "Psychology", (Catalog("PsyArXiv", crossref=CrossrefQuery("10.31234")),)
    ),
    "earth-sciences": Discipline(
        "earth-sciences",
        "Earth and environmental sciences",
        (
            Catalog("EGUsphere", crossref=CrossrefQuery("10.5194", institution="EGUsphere")),
            Catalog("ESS Open Archive", crossref=CrossrefQuery("10.22541", doi_stem="essoar")),
        ),
    ),
    "humanities": Discipline(
        "humanities", "Humanities and social sciences", (Catalog("HAL", feed=HAL_URL),)
    ),
}


class FakeClock:
    """A clock that moves only when slept on, so pacing is checked without waiting."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def source(monkeypatch, clock) -> PapersSource:
    monkeypatch.setattr(papers_module, "load_disciplines", lambda: dict(DISCIPLINES))
    adapter = PapersSource(clock=clock, sleep=clock.sleep)
    adapter._session = FakeSession()
    return adapter


def _fetch(source: PapersSource, *ids: str, **config: Any):
    return source.fetch({"papers": {"disciplines": list(ids)}, "hours_back": 24, **config})


def test_papers_is_a_registered_source() -> None:
    assert SOURCE_REGISTRY.get("papers") is PapersSource


def test_the_picked_disciplines_papers_become_articles(source) -> None:
    """@AC-paper-1."""
    articles = _fetch(source, "chemistry")

    by_link = {a.link: a for a in articles}
    chem = by_link["https://doi.org/10.26434/chemrxiv.1/v1"]
    assert chem.title == "Title of 10.26434/chemrxiv.1/v1"
    assert chem.description == "About 10.26434/chemrxiv.1/v1."
    assert (chem.source, chem.region) == ("ChemRxiv", "Chemistry")
    arxiv = by_link["https://arxiv.org/abs/2612.00001"]
    assert arxiv.description == "The abstract of 2612.00001."
    assert (arxiv.source, arxiv.region) == ("arXiv", "Chemistry")


def test_a_catalog_two_disciplines_share_is_read_once(source) -> None:
    """@AC-paper-1: arXiv serves chemistry and physics here."""
    articles = _fetch(source, "chemistry", "physics")

    assert [url for url, _ in source._session.calls].count(ARXIV_URL) == 1
    links = [a.link for a in articles]
    assert len(links) == len(set(links))
    assert {a.region for a in articles if a.source == "arXiv"} == {"Chemistry"}


def test_a_paper_is_summarised_from_its_abstract(source) -> None:
    """@AC-paper-5: the abstract is the text, so its page is never fetched."""
    articles = _fetch(source, "chemistry")

    assert all(a.text and a.text == a.description for a in articles)


def test_a_revised_paper_is_not_news_again(source) -> None:
    """@AC-paper-6: arXiv replacements, versions above 1, OSF's twin of a revision."""
    links = {a.link for a in _fetch(source, "chemistry", "psychology", "humanities")}

    assert "https://arxiv.org/abs/2612.00003" not in links
    assert "https://arxiv.org/abs/2612.00004" not in links
    assert "https://arxiv.org/abs/2612.00002" in links  # a cross-list is new here
    assert not any("chemrxiv.2" in link or "fghij" in link for link in links)
    assert "https://hal.science/hal-0003v2" not in links
    # OSF: one article per new paper, linked by the DOI that follows the paper.
    assert [link for link in links if "abcde" in link] == ["https://doi.org/10.31234/abcde"]


def test_a_paper_listed_late_is_still_read(source) -> None:
    """@AC-paper-7: the window runs from Crossref's creation, not the paper's date."""
    links = {a.link for a in _fetch(source, "chemistry")}

    assert "https://doi.org/10.26434/chemrxiv.3/v1" in links
    assert "https://doi.org/10.26434/chemrxiv.4/v1" not in links
    assert "https://arxiv.org/abs/2612.00005" not in links


def test_a_server_sharing_a_prefix_is_told_apart(source) -> None:
    articles = _fetch(source, "earth-sciences")

    assert sorted(a.link for a in articles) == [
        "https://doi.org/10.22541/essoar.7/v1",
        "https://doi.org/10.5194/egusphere-2026-1",
    ]
    assert {a.description for a in articles} == {"Earth.", "About 10.5194/egusphere-2026-1."}


def test_hal_titles_lose_their_id_and_a_missing_abstract_is_empty(source) -> None:
    articles = {a.title: a for a in _fetch(source, "humanities")}

    assert set(articles) == {"Un article", "Sans résumé"}
    assert articles["Sans résumé"].description == ""
    assert articles["Sans résumé"].text is None


def test_papers_are_newest_first_within_a_catalog(source) -> None:
    chem = [a for a in _fetch(source, "chemistry") if a.source == "ChemRxiv"]

    assert [a.published for a in chem] == sorted((a.published for a in chem), reverse=True)


def test_each_paper_links_to_its_own_page(source) -> None:
    """@AC-paper-11."""
    for article in _fetch(source, "chemistry", "psychology", "humanities"):
        assert article.link.startswith(
            ("https://doi.org/", "https://arxiv.org/abs/", "https://hal.science/")
        )


def test_a_catalog_that_fails_does_not_stop_the_run(source, caplog) -> None:
    """@AC-paper-9."""
    source._session = FakeSession(failing={"10.26434"})

    with caplog.at_level(logging.ERROR):
        articles = _fetch(source, "chemistry")

    assert {a.source for a in articles} == {"arXiv"}
    assert "Papers: ChemRxiv failed (HTTP 503)" in caplog.text


@pytest.mark.parametrize(
    "content",
    [
        b"<rss><channel><title>Feed error for query: x</title></channel></rss>",
        b"\x00 not a feed",
    ],
)
def test_a_feed_error_fails_that_catalog(source, caplog, content) -> None:
    session = FakeSession()
    session.get = lambda url, **kw: _feed_response(content, url)
    source._session = session

    with caplog.at_level(logging.ERROR):
        assert _fetch(source, "physics") == []
    assert "Papers: arXiv failed" in caplog.text


def test_crossref_is_asked_for_preprints_since_the_window(source, monkeypatch) -> None:
    class HalfPastMidnight(datetime):
        """A fixed clock: the date asked for must not depend on when tests run."""

        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 12, 0, 30, tzinfo=tz)

    monkeypatch.setattr(papers_module, "datetime", HalfPastMidnight)
    _fetch(source, "psychology")

    [(url, params)] = source._session.calls
    assert url == "https://api.crossref.org/works"
    assert params["filter"] == (
        "prefix:10.31234,type:posted-content,from-created-date:2026-12-11"
    )
    assert (params["sort"], params["order"], params["cursor"]) == ("created", "desc", "*")


def test_crossref_pages_until_the_window_is_passed(source) -> None:
    pages = [
        {"items": [_record("10.31234/p1_v1", 1)], "next-cursor": "c2"},
        {"items": [_record("10.31234/p2_v1", 30)], "next-cursor": "c3"},
        {"items": [_record("10.31234/p3_v1", 40)], "next-cursor": "c4"},
    ]
    cursors: list[str] = []

    def get(url, params=None, headers=None, timeout=None):
        cursors.append(params["cursor"])
        body = {"message": pages[len(cursors) - 1]}
        return SimpleNamespace(status_code=200, json=lambda: body)

    source._session.get = get

    articles = _fetch(source, "psychology")

    assert cursors == ["*", "c2"]
    assert [a.link for a in articles] == ["https://doi.org/10.31234/p1_v1"]


def test_an_answer_that_is_not_crossref_fails_that_catalog(source, caplog) -> None:
    def get(url, params=None, headers=None, timeout=None):
        return SimpleNamespace(status_code=200, json=lambda: {"status": "ok"})

    source._session.get = get

    with caplog.at_level(logging.ERROR):
        assert _fetch(source, "psychology") == []
    assert "Papers: PsyArXiv failed (an answer that is not Crossref's)" in caplog.text

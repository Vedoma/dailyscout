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


@pytest.fixture
def source(monkeypatch) -> PapersSource:
    monkeypatch.setattr(papers_module, "load_disciplines", lambda: dict(DISCIPLINES))
    adapter = PapersSource()
    adapter._session = FakeSession()
    return adapter


def _fetch(source: PapersSource, *ids: str, **config: Any):
    return source.fetch({"papers": {"disciplines": list(ids)}, "hours_back": 24, **config})


def test_papers_is_a_registered_source() -> None:
    assert SOURCE_REGISTRY.get("papers") is PapersSource


def test_hal_titles_lose_their_id_and_a_missing_abstract_is_empty(source) -> None:
    articles = {a.title: a for a in _fetch(source, "humanities")}

    assert set(articles) == {"Un article", "Sans résumé"}
    assert articles["Sans résumé"].description == ""
    assert articles["Sans résumé"].text is None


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

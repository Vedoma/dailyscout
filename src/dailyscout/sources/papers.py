# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Research papers as a source (ADR-0030).

The reader picks disciplines; the shipped catalog (``feeds/papers.json``) says
which catalogs serve each. A catalog is an RSS feed (arXiv, HAL) or a Crossref
query by DOI prefix. Each catalog is read once a run, even when two picked
disciplines share it, and the window is measured from when the catalog listed
the paper, so a paper listed late is still read. A revised paper is not news.

Every paper's abstract is its ``text``, so its summary is written from the
abstract and its page is never fetched (ADR-0017). A catalog that fails is
logged by name and contributes nothing; the others still arrive.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import feedparser
import requests

from .. import __version__
from ..helpers import html_to_text, run_with_deadline
from ..models import NewsArticle
from .base import SourceAdapter
from .papers_catalog import Catalog, CrossrefQuery, load_disciplines

logger = logging.getLogger(__name__)

#: As for feeds (NFR-001): per socket operation, and per request in all.
SOCKET_TIMEOUT_SECONDS = 10
DEADLINE_SECONDS = 30

DESCRIPTION_LIMIT = 500

CROSSREF_URL = "https://api.crossref.org/works"
#: Records per page, and pages per catalog: a guard against a runaway query.
CROSSREF_ROWS = 200
CROSSREF_MAX_PAGES = 10

#: arXiv announces revisions too; they are not news (``@AC-paper-6``).
REVISION_ANNOUNCEMENTS = {"replace", "replace-cross"}

#: ``arXiv:2612.15579v1 Announce Type: new Abstract: …`` before the abstract.
_ARXIV_PREAMBLE = re.compile(r"^\s*arXiv:\S+\s+Announce Type:\s*\S+\s*Abstract:\s*")
#: HAL prefixes each title with the record's id: ``[hal-05906515] …``.
_HAL_ID = re.compile(r"^\[[a-z]+-\d+\]\s*")
#: A version at the end of a link or DOI: ``…v2``, ``/v2``, ``_v2``, ``.v2``, ``-v2``.
_LINK_VERSION = re.compile(r"v(\d+)$")
_DOI_VERSION = re.compile(r"[-_/.]v(\d+)$")
#: Crossref's JATS abstracts often open with a heading.
#: ``Abstract`` as a heading line, or ``Abstract.`` or ``Abstract:`` before the text.
_ABSTRACT_HEADING = re.compile(r"^\s*abstract(?:\s*\n|[:.])\s*", re.IGNORECASE)


class PaperCatalogError(RuntimeError):
    """A catalog could not be read; it contributes nothing this run."""


@dataclass
class Paper:
    """A paper read from a catalog, with the time the catalog listed it."""

    article: NewsArticle
    listed: datetime


def _iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _plain(text: str | None) -> str:
    """Markup (HTML or Crossref's JATS) as plain text on one line per block."""
    if not text:
        return ""
    text = re.sub(r"<(/?)jats:", r"<\1", text)
    return html_to_text(text).strip()


def _article(
    title: str,
    link: str,
    abstract: str,
    catalog: Catalog,
    region: str,
    listed: datetime,
    text_limit: int,
) -> Paper:
    return Paper(
        article=NewsArticle(
            title=" ".join(title.split()),
            link=link,
            description=abstract[:DESCRIPTION_LIMIT],
            published=_iso(listed),
            source=catalog.name,
            region=region,
            text=abstract[:text_limit] or None,
        ),
        listed=listed,
    )


class PapersSource(SourceAdapter):
    """New papers of the disciplines in ``papers.disciplines``, in the window."""

    def __init__(self) -> None:
        self._session = requests.Session()

    def fetch(self, config: dict[str, Any]) -> list[NewsArticle]:
        """Read every picked discipline's catalogs once, newest papers first."""
        settings = config.get("papers") or {}
        start = datetime.now(timezone.utc) - timedelta(
            hours=config.get("hours_back", 24)
        )
        text_limit: int = config.get("article_text_max_chars", 4000)

        articles: list[NewsArticle] = []
        seen: set[str] = set()
        for catalog, region in self._catalogs(settings.get("disciplines") or []):
            try:
                papers = self._read(catalog, region, start, text_limit)
            except Exception as exc:
                logger.error(
                    "Papers: %s failed (%s); it contributes nothing this run.",
                    catalog.name,
                    exc,
                )
                continue
            fresh = [p for p in papers if p.article.link not in seen]
            seen.update(p.article.link for p in fresh)
            fresh.sort(key=lambda p: p.listed, reverse=True)
            logger.info("Papers: %s — %d paper(s)", catalog.name, len(fresh))
            articles += [p.article for p in fresh]
        logger.info("Papers: %d paper(s) in all", len(articles))
        return articles

    @staticmethod
    def _catalogs(ids: list[str]) -> list[tuple[Catalog, str]]:
        """Each picked discipline's catalogs, once each, with the first discipline's name."""
        disciplines = load_disciplines()
        chosen: dict[Catalog, str] = {}
        for discipline_id in ids:
            discipline = disciplines.get(discipline_id)
            if discipline is None:
                logger.warning("Papers: unknown discipline %r skipped.", discipline_id)
                continue
            for catalog in discipline.catalogs:
                chosen.setdefault(catalog, discipline.name)
        return list(chosen.items())

    def _read(
        self, catalog: Catalog, region: str, start: datetime, text_limit: int
    ) -> list[Paper]:
        if catalog.feed is not None:
            return self._read_feed(catalog, catalog.feed, region, start, text_limit)
        if catalog.crossref is not None:
            return self._read_crossref(
                catalog, catalog.crossref, region, start, text_limit
            )
        raise PaperCatalogError("neither a feed nor a Crossref query")

    def _get(self, url: str, params: dict[str, Any] | None = None) -> requests.Response:
        """One request, bounded in time; an HTTP error fails the catalog."""
        headers = {"User-Agent": f"dailyscout/{__version__}"}

        def call() -> requests.Response:
            return self._session.get(
                url, params=params, headers=headers, timeout=SOCKET_TIMEOUT_SECONDS
            )

        try:
            response = run_with_deadline(call, DEADLINE_SECONDS, f"papers {url}")
        except Exception as exc:
            raise PaperCatalogError(f"request failed: {exc}") from None
        if response.status_code != 200:
            raise PaperCatalogError(f"HTTP {response.status_code}")
        return response

    # Feeds: arXiv and HAL.

    def _read_feed(
        self,
        catalog: Catalog,
        url: str,
        region: str,
        start: datetime,
        text_limit: int,
    ) -> list[Paper]:
        response = self._get(url)
        feed = feedparser.parse(
            response.content,
            response_headers={
                "content-type": response.headers.get("Content-Type", ""),
                "content-location": response.url,
            },
        )
        if feed.bozo and not feed.entries and not feed.get("feed"):
            raise PaperCatalogError(f"not a feed ({feed.get('bozo_exception')})")
        title = feed.get("feed", {}).get("title", "")
        if title.startswith("Feed error"):
            raise PaperCatalogError(title)
        papers: list[Paper] = []
        for entry in feed.entries:
            if entry.get("arxiv_announce_type") in REVISION_ANNOUNCEMENTS:
                continue
            link = entry.get("link", "")
            version = _LINK_VERSION.search(link)
            if version and int(version.group(1)) > 1:
                continue
            parsed = entry.get("published_parsed")
            if not link or not parsed:
                continue
            year, month, day, hour, minute, second = parsed[:6]
            listed = datetime(
                year, month, day, hour, minute, second, tzinfo=timezone.utc
            )
            if listed < start:
                continue
            abstract = _plain(entry.get("summary", ""))
            abstract = _ARXIV_PREAMBLE.sub("", abstract)
            if abstract == "[...]":
                abstract = ""
            name = _HAL_ID.sub("", entry.get("title", ""))
            papers.append(
                _article(name, link, abstract, catalog, region, listed, text_limit)
            )
        return papers

    # Crossref: preprint servers by DOI prefix.

    def _read_crossref(
        self,
        catalog: Catalog,
        query: CrossrefQuery,
        region: str,
        start: datetime,
        text_limit: int,
    ) -> list[Paper]:
        """``posted-content`` created since the window opened, newest first."""
        params: dict[str, Any] = {
            "filter": f"prefix:{query.prefix},type:posted-content,"
            f"from-created-date:{start:%Y-%m-%d}",
            "sort": "created",
            "order": "desc",
            "rows": CROSSREF_ROWS,
            "cursor": "*",
        }
        records: list[dict[str, Any]] = []
        for _ in range(CROSSREF_MAX_PAGES):
            message = self._crossref_page(params)
            items = message.get("items") or []
            records += items
            cursor = message.get("next-cursor")
            if not items or not cursor or _created(items[-1]) < start:
                break
            params["cursor"] = cursor
        papers: list[Paper] = []
        for record in _first_versions(r for r in records if _matches(r, query)):
            listed = _created(record)
            if listed < start:
                continue
            titles = record.get("title") or [""]
            papers.append(
                _article(
                    _plain(titles[0]),
                    f"https://doi.org/{record['DOI']}",
                    _ABSTRACT_HEADING.sub("", _plain(record.get("abstract"))),
                    catalog,
                    region,
                    listed,
                    text_limit,
                )
            )
        return papers

    def _crossref_page(self, params: dict[str, Any]) -> dict[str, Any]:
        response = self._get(CROSSREF_URL, params)
        try:
            message: dict[str, Any] = response.json()["message"]
        except (ValueError, KeyError, TypeError):
            raise PaperCatalogError("an answer that is not Crossref's") from None
        return message


def _created(record: dict[str, Any]) -> datetime:
    """When Crossref first registered the record: the catalog's listing time."""
    stamp = (record.get("created") or {}).get("date-time", "")
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return datetime.min.replace(tzinfo=timezone.utc)


def _matches(record: dict[str, Any], query: CrossrefQuery) -> bool:
    """A preprint (not a supplement) of this query's server."""
    if record.get("subtype", "preprint") != "preprint" or not record.get("DOI"):
        return False
    if query.institution is not None and not any(
        place.get("name") == query.institution
        for place in record.get("institution") or []
    ):
        return False
    suffix = record["DOI"].split("/", 1)[-1].lower()
    return query.doi_stem is None or suffix.startswith(query.doi_stem.lower())


def _first_versions(records: Any) -> list[dict[str, Any]]:
    """One record per paper new in the window; revisions dropped (``@AC-paper-6``).

    Versions of one paper share a DOI once the version is removed. A paper is
    new when its first version is among the records, or when its server
    versions nothing (bioRxiv). OSF servers register a version-less DOI with
    every version, so a paper whose records are a version above 1 and that
    twin is a revision. The version-less DOI, which follows the paper, is
    linked when there is one.
    """
    papers: dict[str, list[tuple[int | None, dict[str, Any]]]] = {}
    for record in records:
        doi = record["DOI"].lower()
        match = _DOI_VERSION.search(doi)
        stem = doi[: match.start()] if match else doi
        papers.setdefault(stem, []).append(
            (int(match.group(1)) if match else None, record)
        )
    kept: list[dict[str, Any]] = []
    for versions in papers.values():
        numbers = {number for number, _ in versions}
        if numbers - {None} and 1 not in numbers:
            continue
        unversioned = [r for n, r in versions if n is None]
        first = [r for n, r in versions if n == 1]
        chosen = dict((first or unversioned)[0])
        if unversioned:
            chosen["DOI"] = unversioned[0]["DOI"]
        kept.append(chosen)
    return kept

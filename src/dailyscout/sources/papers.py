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
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlsplit

import feedparser
import requests

from .. import __version__
from ..helpers import error_name, html_to_text, run_with_deadline
from ..models import NewsArticle, SourceCheck
from .base import SourceAdapter
from .papers_catalog import Catalog, CrossrefQuery, load_disciplines

logger = logging.getLogger(__name__)

#: As for feeds (NFR-001): per socket operation, and per request in all.
SOCKET_TIMEOUT_SECONDS = 10
DEADLINE_SECONDS = 30

DESCRIPTION_LIMIT = 500

#: Papers kept per run across all catalogs, unless ``papers.max_per_run`` says.
DEFAULT_MAX_PER_RUN = 200

CROSSREF_HOST = "api.crossref.org"
CROSSREF_URL = f"https://{CROSSREF_HOST}/works"
#: Crossref's list-query limits since 2026-07-21, used until its own headers
#: state one: one request a second, or three with a contact address.
CROSSREF_SPACING_SECONDS = 1.0
CROSSREF_POLITE_SPACING_SECONDS = 1 / 3
#: arXiv asks for no more than one request every three seconds.
ARXIV_SPACING_SECONDS = 3.0
#: The longest a ``Retry-After`` is honoured for, so a run cannot stall.
MAX_RETRY_AFTER_SECONDS = 60.0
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


class _Pacer:
    """Requests to one host one at a time, each at least its spacing after the last.

    The clock and the sleep are injected, so tests never wait.
    """

    def __init__(
        self, clock: Callable[[], float], sleep: Callable[[float], None]
    ) -> None:
        self._clock, self._sleep = clock, sleep
        self._next: dict[str, float] = {}

    def wait(self, host: str) -> None:
        delay = self._next.get(host, 0.0) - self._clock()
        if delay > 0:
            self._sleep(delay)

    def space(self, host: str, seconds: float) -> None:
        self._next[host] = self._clock() + seconds


def _stated_spacing(headers: Any) -> float | None:
    """Crossref's stated limit as seconds between requests: ``1`` per ``1s`` is 1.0."""
    try:
        limit = int(headers.get("x-rate-limit-limit", ""))
        interval = float(str(headers.get("x-rate-limit-interval", "")).rstrip("s"))
    except (TypeError, ValueError):
        return None
    return interval / limit if limit > 0 and interval > 0 else None


def _retry_after(headers: Any) -> float:
    try:
        seconds = float(headers.get("Retry-After", 0))
    except (TypeError, ValueError):
        return 0.0
    return min(max(seconds, 0.0), MAX_RETRY_AFTER_SECONDS)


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

    def __init__(
        self,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._session = requests.Session()
        self._pacer = _Pacer(clock, sleep)
        self._contact: str | None = None
        self._limit = DEFAULT_MAX_PER_RUN
        self._checks: list[SourceCheck] = []

    def checks(self) -> list[SourceCheck]:
        """One per catalog, with the papers it gave after the run's bound."""
        return list(self._checks)

    def fetch(self, config: dict[str, Any]) -> list[NewsArticle]:
        """Read every picked discipline's catalogs once, then keep the bound by turns."""
        settings = config.get("papers") or {}
        start = datetime.now(timezone.utc) - timedelta(
            hours=config.get("hours_back", 24)
        )
        text_limit: int = config.get("article_text_max_chars", 4000)
        self._limit = settings.get("max_per_run", DEFAULT_MAX_PER_RUN)
        self._contact = settings.get("contact_email")

        self._checks = []
        shares: list[tuple[Catalog, list[Paper]]] = []
        seen: set[str] = set()
        catalogs = self._catalogs(settings.get("disciplines") or [])
        named = Counter(catalog.name for catalog, _ in catalogs)
        gave: list[tuple[SourceCheck, list[Paper]]] = []
        for catalog, region in catalogs:
            # arXiv is a catalog of its own in several disciplines.
            name = (
                catalog.name
                if named[catalog.name] == 1
                else f"{catalog.name} ({region})"
            )
            try:
                papers = self._read(catalog, region, start, text_limit)
            except Exception as exc:
                logger.error(
                    "Papers: %s failed (%s); it contributes nothing this run.",
                    catalog.name,
                    exc,
                )
                gave.append((SourceCheck(name, False, problem=_why(exc)), []))
                continue
            fresh = [p for p in papers if p.article.link not in seen]
            seen.update(p.article.link for p in fresh)
            fresh.sort(key=lambda p: p.listed, reverse=True)
            shares.append((catalog, fresh))
            gave.append((SourceCheck(name, True), fresh))
        articles = _by_turns(shares, self._limit)
        kept = {id(article) for article in articles}
        self._checks = [
            replace(check, articles=sum(1 for p in papers if id(p.article) in kept))
            for check, papers in gave
        ]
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
        """One request, paced per host and bounded in time; an HTTP error fails the catalog.

        The reader's ``contact_email`` goes to Crossref only, as ``mailto`` in the
        ``User-Agent``, which selects its polite pool (``@AC-paper-10``).
        """
        host = urlsplit(url).hostname or ""
        agent = f"dailyscout/{__version__}"
        if host == CROSSREF_HOST and self._contact:
            agent += f" (mailto:{self._contact})"
        headers = {"User-Agent": agent}

        def call() -> requests.Response:
            return self._session.get(
                url, params=params, headers=headers, timeout=SOCKET_TIMEOUT_SECONDS
            )

        self._pacer.wait(host)
        try:
            response = run_with_deadline(call, DEADLINE_SECONDS, f"papers {url}")
        except Exception as exc:
            self._pacer.space(host, self._spacing(host, None))
            raise PaperCatalogError(f"request failed: {exc}") from None
        answered = getattr(response, "headers", None) or {}
        self._pacer.space(host, self._spacing(host, answered))
        if response.status_code == 429:
            self._pacer.space(
                host, max(self._spacing(host, answered), _retry_after(answered))
            )
            raise PaperCatalogError("HTTP 429, too many requests; stopped for this run")
        if response.status_code != 200:
            raise PaperCatalogError(f"HTTP {response.status_code}")
        return response

    def _spacing(self, host: str, headers: Any) -> float:
        """Seconds the next request to *host* waits after this one."""
        if host == CROSSREF_HOST:
            stated = _stated_spacing(headers) if headers is not None else None
            if stated is not None:
                return stated
            if self._contact:
                return CROSSREF_POLITE_SPACING_SECONDS
            return CROSSREF_SPACING_SECONDS
        if host == "arxiv.org" or host.endswith(".arxiv.org"):
            return ARXIV_SPACING_SECONDS
        return 0.0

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
            message = self._crossref_page(dict(params))
            items = message.get("items") or []
            records += items
            cursor = message.get("next-cursor")
            if not items or not cursor or _created(items[-1]) < start:
                break
            # No catalog can contribute more than the bound, so stop reading there.
            mine = [r for r in records if _matches(r, query)]
            if len(_first_versions(mine)) >= self._limit:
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


def _by_turns(
    shares: list[tuple[Catalog, list[Paper]]], bound: int
) -> list[NewsArticle]:
    """At most *bound* papers, each catalog giving its newest in turn (``@AC-paper-8``)."""
    kept = [0] * len(shares)
    articles: list[NewsArticle] = []
    while len(articles) < bound:
        before = len(articles)
        for index, (_, papers) in enumerate(shares):
            if kept[index] < len(papers) and len(articles) < bound:
                articles.append(papers[kept[index]].article)
                kept[index] += 1
        if len(articles) == before:
            break
    read = 0
    for (catalog, papers), count in zip(shares, kept):
        read += len(papers)
        logger.info(
            "Papers: %s — %d read, %d kept, %d left out",
            catalog.name,
            len(papers),
            count,
            len(papers) - count,
        )
    if read > len(articles):
        logger.info(
            "Papers: %d kept of %d read; %d left out by papers.max_per_run (%d).",
            len(articles),
            read,
            read - len(articles),
            bound,
        )
    else:
        logger.info("Papers: %d paper(s) in all", len(articles))
    return articles


def _why(exc: Exception) -> str:
    """Why a catalog gave nothing; ours say it in words, others by their kind."""
    return str(exc)[:200] if isinstance(exc, PaperCatalogError) else error_name(exc)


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

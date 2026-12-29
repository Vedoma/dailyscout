# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Render the knowledge base from stored extractions (ADR-0023 What is rendered).

Pure: no model, no clock, no disk. The same snapshot and settings give the same
files, byte for byte (``@AC-kb-3``); the command writes them. Everything from
the store, which is third-party or model text, goes through ADR-0019's
Markdown escaping, and only ``http(s)`` article links are live (``@AC-kb-8``).
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from ..impact_report import Event, markdown_events
from ..profile import resolve_profile
from ..safe_text import is_web_link, markdown_link, markdown_text
from ..store.base import KBCitation, KBSnapshot
from .areas import AREAS, area_of

GENERATED = (
    "<!-- Written by `dailyscout kb build`. Edits here are overwritten; "
    "keep your own notes in notes/. -->"
)


@dataclass
class _Page:
    """One organisation or theme page, and the articles that cite it."""

    kind: str  # "organisation", "theme", "topic" or "area"
    title: str
    path: str = ""
    # link -> statement ("" for a theme)
    statements: dict[str, str] = field(default_factory=dict)


def _slug(name: str) -> str:
    """Lower-case ASCII words joined by hyphens; never empty."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")
    return slug or "page"


def _assign_paths(pages: list[_Page], directory: str) -> None:
    """Give each page a unique path; collisions get a suffix in name order."""
    taken: set[str] = set()
    for page in sorted(pages, key=lambda p: (p.title.casefold(), p.title)):
        base = _slug(page.title)
        slug, n = base, 2
        while slug in taken:
            slug, n = f"{base}-{n}", n + 1
        taken.add(slug)
        page.path = f"{directory}/{slug}.md"


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def _date(citation: KBCitation) -> str:
    return citation.delivered_at[:10]


def _month(citation: KBCitation) -> str:
    """``YYYY-MM`` of delivery; ``undated`` for a value that is not ISO-8601.

    The month becomes a file name, so nothing else may reach it.
    """
    month = citation.delivered_at[:7]
    return month if re.fullmatch(r"\d{4}-\d{2}", month) else "undated"


def _newest_first(citations: Iterable[KBCitation]) -> list[KBCitation]:
    return sorted(citations, key=lambda c: (c.delivered_at, c.link), reverse=True)


def _article_link(citation: KBCitation) -> str:
    """The article's title, linked only when its link is a web link (ADR-0019)."""
    title = markdown_text(citation.title) or markdown_text(citation.link)
    if is_web_link(citation.link):
        return f"[{title}]({markdown_link(citation.link)})"
    return title


def _citation(citation: KBCitation) -> str:
    """``[Title](link), Source, delivered YYYY-MM-DD``: the source of a statement.

    An article kept but never delivered (ADR-0031) reads ``read YYYY-MM-DD``.
    """
    parts = [_article_link(citation)]
    if citation.source:
        parts.append(markdown_text(citation.source))
    seen = "delivered" if citation.delivered else "read"
    parts.append(f"{seen} {markdown_text(_date(citation))}")
    return ", ".join(parts)


def _key(name: str) -> str:
    """A topic's or place's grouping key: case and spacing ignored (ADR-0031)."""
    return " ".join(name.split()).casefold()


def _most_used(spellings: dict[str, int]) -> str:
    """The spelling the model used most, then the first in code-point order."""
    return min(spellings, key=lambda s: (-spellings[s], s))


def _page_link(page: _Page, prefix: str) -> str:
    return f"[{markdown_text(page.title)}]({prefix}{page.path})"


class _Model:
    """The snapshot grouped into pages, under the current settings."""

    def __init__(
        self,
        snapshot: KBSnapshot,
        min_mentions: int,
        watch: list[str],
        interests: list[str],
    ) -> None:
        self.citations = {c.link: c for c in snapshot.citations}
        self.builds = list(snapshot.builds)
        watched = {w.strip().casefold() for w in watch}

        # Organisations: grouped ignoring case (ADR-0023), aliases not merged.
        spellings: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        org_statements: dict[str, dict[str, str]] = defaultdict(dict)
        theme_links: dict[str, dict[str, str]] = defaultdict(dict)
        # Topics and places (ADR-0031), grouped ignoring case and spacing.
        topic_spellings: dict[str, dict[str, int]] = defaultdict(
            lambda: defaultdict(int)
        )
        topic_statements: dict[str, dict[str, str]] = defaultdict(dict)
        place_spellings: dict[str, dict[str, int]] = defaultdict(
            lambda: defaultdict(int)
        )
        # area -> link -> [(place key, statement)]
        area_entries: dict[str, dict[str, list[tuple[str, str]]]] = defaultdict(
            lambda: defaultdict(list)
        )
        # The build in which each (page key, link) first appeared.
        self.first_seen: dict[tuple[str, str], int] = {}
        for mention in snapshot.mentions:
            if mention.link not in self.citations:
                continue
            build = mention.build_id or 0
            if mention.kind == "organisation":
                key = mention.name.casefold()
                spellings[key][mention.name] += 1
                org_statements[key].setdefault(mention.link, mention.statement)
                self.first_seen.setdefault((f"o:{key}", mention.link), build)
            elif mention.kind == "theme" and mention.name in interests:
                theme_links[mention.name].setdefault(mention.link, "")
                self.first_seen.setdefault((f"t:{mention.name}", mention.link), build)
            elif mention.kind == "topic":
                key = _key(mention.name)
                topic_spellings[key][mention.name] += 1
                topic_statements[key].setdefault(mention.link, mention.statement)
                self.first_seen.setdefault((f"c:{key}", mention.link), build)
            elif mention.kind == "place":
                area = area_of(mention.name)
                if area is None:
                    continue
                key = _key(mention.name)
                place_spellings[key][mention.name] += 1
                area_entries[area][mention.link].append((key, mention.statement))
                self.first_seen.setdefault((f"a:{area}", mention.link), build)

        self.pages: dict[str, _Page] = {}
        self.thresholds: dict[str, int] = {}
        for key, statements in org_statements.items():
            if len(statements) < min_mentions and key not in watched:
                continue
            # The spelling the model used most, then the first in code-point order.
            title = min(spellings[key], key=lambda s: (-spellings[key][s], s))
            self.pages[f"o:{key}"] = _Page("organisation", title, statements=statements)
            self.thresholds[f"o:{key}"] = 1 if key in watched else min_mentions
        for theme in interests:
            if theme_links.get(theme):
                self.pages[f"t:{theme}"] = _Page(
                    "theme", theme, statements=theme_links[theme]
                )
                self.thresholds[f"t:{theme}"] = 1
        for key, statements in topic_statements.items():
            if len(statements) < min_mentions:
                continue
            title = _most_used(topic_spellings[key])
            self.pages[f"c:{key}"] = _Page("topic", title, statements=statements)
            self.thresholds[f"c:{key}"] = min_mentions
        self.place_names = {key: _most_used(s) for key, s in place_spellings.items()}
        # area -> place title -> distinct articles
        self.area_places: dict[str, dict[str, int]] = {}
        for area in AREAS:
            entries = area_entries.get(area)
            if not entries:
                continue
            statements = {
                link: "; ".join(
                    f"{self.place_names[key]}: {statement}" for key, statement in pairs
                )
                for link, pairs in entries.items()
            }
            self.pages[f"a:{area}"] = _Page("area", area, statements=statements)
            self.thresholds[f"a:{area}"] = 1
            counts: dict[str, int] = defaultdict(int)
            for pairs in entries.values():
                for name in {self.place_names[key] for key, _ in pairs}:
                    counts[name] += 1
            self.area_places[area] = dict(counts)
        _assign_paths(self.organisations, "organisations")
        _assign_paths(self.themes, "themes")
        _assign_paths(self.topics, "topics")
        _assign_paths(self.areas, "areas")

        # Which pages cite each article, for the timeline; every article
        # concerns some area, so area pages are left out of it.
        self.cited_by: dict[str, list[_Page]] = defaultdict(list)
        for page in self.organisations + self.themes + self.topics:
            for link in page.statements:
                self.cited_by[link].append(page)

        self.months: dict[str, list[KBCitation]] = defaultdict(list)
        for citation in self.citations.values():
            self.months[_month(citation)].append(citation)

    @property
    def organisations(self) -> list[_Page]:
        pages = [p for p in self.pages.values() if p.kind == "organisation"]
        return sorted(pages, key=lambda p: (p.title.casefold(), p.title))

    @property
    def themes(self) -> list[_Page]:
        pages = [p for p in self.pages.values() if p.kind == "theme"]
        return sorted(pages, key=lambda p: (p.title.casefold(), p.title))

    @property
    def topics(self) -> list[_Page]:
        pages = [p for p in self.pages.values() if p.kind == "topic"]
        return sorted(pages, key=lambda p: (p.title.casefold(), p.title))

    @property
    def areas(self) -> list[_Page]:
        """Area pages in :data:`AREAS` order, not alphabetical."""
        return [self.pages[f"a:{a}"] for a in AREAS if f"a:{a}" in self.pages]


def _organisation_page(model: _Model, page: _Page) -> str:
    citations = _newest_first(model.citations[link] for link in page.statements)
    lines = [
        GENERATED,
        "",
        f"# {markdown_text(page.title)}",
        "",
        f"Organisation · {_plural(len(citations), 'article')} · [Index](../index.md)",
        "",
    ]
    for citation in citations:
        lines.append(f"- {markdown_text(page.statements[citation.link])}")
        lines.append(f"  — {_citation(citation)}")
    return "\n".join(lines) + "\n"


def _theme_page(model: _Model, page: _Page) -> str:
    citations = _newest_first(model.citations[link] for link in page.statements)
    lines = [
        GENERATED,
        "",
        f"# {markdown_text(page.title)}",
        "",
        f"Interest · {_plural(len(citations), 'article')} · [Index](../index.md)",
        "",
    ]
    for citation in citations:
        lines.append(f"- {_citation(citation)}")
        organisations = [
            p for p in model.cited_by[citation.link] if p.kind == "organisation"
        ]
        if organisations:
            lines.append(
                "  — " + ", ".join(_page_link(p, "../") for p in organisations)
            )
    return "\n".join(lines) + "\n"


def _topic_page(model: _Model, page: _Page) -> str:
    citations = _newest_first(model.citations[link] for link in page.statements)
    lines = [
        GENERATED,
        "",
        f"# {markdown_text(page.title)}",
        "",
        f"Topic · {_plural(len(citations), 'article')} · [Index](../index.md)",
        "",
    ]
    for citation in citations:
        lines.append(f"- {markdown_text(page.statements[citation.link])}")
        lines.append(f"  — {_citation(citation)}")
    return "\n".join(lines) + "\n"


def _area_page(model: _Model, page: _Page) -> str:
    citations = _newest_first(model.citations[link] for link in page.statements)
    places = model.area_places[page.title]
    lines = [
        GENERATED,
        "",
        f"# {markdown_text(page.title)}",
        "",
        f"Area · {_plural(len(citations), 'article')} · [Index](../index.md)",
        "",
        "## Places",
        "",
    ]
    for name in sorted(places, key=lambda n: (-places[n], n.casefold(), n)):
        lines.append(f"- {markdown_text(name)} — {_plural(places[name], 'article')}")
    lines += ["", "## Articles", ""]
    for citation in citations:
        lines.append(f"- {markdown_text(page.statements[citation.link])}")
        lines.append(f"  — {_citation(citation)}")
    return "\n".join(lines) + "\n"


def _month_page(model: _Model, month: str) -> str:
    citations = _newest_first(model.months[month])
    lines = [
        GENERATED,
        "",
        f"# {month}",
        "",
        f"Timeline · {_plural(len(citations), 'article')} · [Index](../index.md)",
        "",
    ]
    for citation in citations:
        lines.append(f"- {_citation(citation)}")
        pages = model.cited_by[citation.link]
        if pages:
            lines.append("  — " + ", ".join(_page_link(p, "../") for p in pages))
    return "\n".join(lines) + "\n"


def _stake_page(page: _Page, found: list[Event]) -> str:
    """What has affected one stake, newest first (ADR-0036)."""
    lines = [
        GENERATED,
        "",
        f"# {markdown_text(page.title)}",
        "",
        f"At stake · {_plural(len(found), 'impact')} · [Index](../index.md)",
        "",
        *markdown_events(found),
    ]
    return "\n".join(lines) + "\n"


def _index(model: _Model, stakes: list[tuple[_Page, list[Event]]]) -> str:
    kept = sum(1 for c in model.citations.values() if not c.delivered)
    if kept:
        built_from = (
            f"{_plural(len(model.citations), 'article')}, "
            f"{kept} of them read but not delivered"
        )
    else:
        built_from = _plural(len(model.citations), "delivered article")
    lines = [
        GENERATED,
        "",
        "# Knowledge base",
        "",
        f"Built by Daily Scout from {built_from}. "
        "See the [change log](changelog.md). Your own notes belong in `notes/`, which "
        "the build never reads or changes.",
    ]
    if stakes:
        lines += ["", "## At stake", ""]
        lines += [
            f"- {_page_link(page, '')} — {_plural(len(found), 'impact')}"
            for page, found in stakes
        ]
    sections = [
        ("Organisations", model.organisations),
        ("Themes", model.themes),
        ("Topics", model.topics),
        ("Areas", model.areas),
    ]
    for heading, pages in sections:
        lines += ["", f"## {heading}", ""]
        if not pages:
            lines.append("None yet.")
        for page in pages:
            lines.append(
                f"- {_page_link(page, '')} — {_plural(len(page.statements), 'article')}"
            )
    lines += ["", "## Timeline", ""]
    for month in sorted(model.months, reverse=True):
        lines.append(
            f"- [{month}](timeline/{month}.md) — "
            f"{_plural(len(model.months[month]), 'article')}"
        )
    return "\n".join(lines) + "\n"


def _changelog(model: _Model) -> str:
    """Per build, newest first: the pages created and changed, and by which articles.

    Derived from the build ids stored with each mention and citation, so it is
    as reproducible as the pages (``@AC-kb-6``). A page is created in the build
    where it first reaches its threshold, and changed in any later build that
    adds an article to it.
    """
    # page key -> build -> links first seen in that build
    added: dict[str, dict[int, list[str]]] = defaultdict(lambda: defaultdict(list))
    for (key, link), build in model.first_seen.items():
        if key in model.pages:
            added[key][build].append(link)
    for citation in model.citations.values():
        added[f"m:{_month(citation)}"][citation.build_id or 0].append(citation.link)

    created: dict[int, list[tuple[str, list[str]]]] = defaultdict(list)
    changed: dict[int, list[tuple[str, list[str]]]] = defaultdict(list)
    for key, by_build in added.items():
        if key.startswith("m:"):
            label = f"[{key[2:]}](timeline/{key[2:]}.md)"
            threshold = 1
        else:
            label = _page_link(model.pages[key], "")
            threshold = model.thresholds[key]
        total = 0
        for build in sorted(by_build):
            links = sorted(by_build[build])
            before = total
            total += len(links)
            if before < threshold <= total:
                created[build].append((label, links))
            elif before >= threshold:
                changed[build].append((label, links))

    lines = [GENERATED, "", "# Change log", "", "[Index](index.md)"]
    builds = sorted(model.builds, key=lambda b: b.id, reverse=True)
    for finished in builds:
        extracted = sum(
            1 for c in model.citations.values() if c.build_id == finished.id
        )
        lines += [
            "",
            f"## Build {finished.id} — {markdown_text(finished.finished_at)}",
            "",
            f"{_plural(extracted, 'article')} extracted.",
        ]
        for heading, entries in (
            ("Created", created[finished.id]),
            ("Changed", changed[finished.id]),
        ):
            if not entries:
                continue
            lines += ["", f"{heading}:", ""]
            for label, links in sorted(entries):
                sources = ", ".join(
                    _article_link(model.citations[link]) for link in links
                )
                lines.append(f"- {label} — from {sources}")
    return "\n".join(lines) + "\n"


def render(
    snapshot: KBSnapshot,
    *,
    min_mentions: int = 3,
    watch: list[str] | None = None,
    interests: list[str] | None = None,
    stakes: list[tuple[str, list[Event]]] | None = None,
) -> dict[str, str]:
    """Return every knowledge-base file as ``{relative path: content}``, sorted.

    *stakes* are the reader's stakes with what affected each, one page per
    stake. Empty when the snapshot cites nothing.
    """
    if not snapshot.citations:
        return {}
    model = _Model(snapshot, min_mentions, watch or [], interests or [])
    affected = [(_Page("stake", name), found) for name, found in stakes or []]
    _assign_paths([page for page, _ in affected], "stakes")
    files = {"index.md": _index(model, affected), "changelog.md": _changelog(model)}
    for page, found in affected:
        files[page.path] = _stake_page(page, found)
    for page in model.organisations:
        files[page.path] = _organisation_page(model, page)
    for page in model.themes:
        files[page.path] = _theme_page(model, page)
    for page in model.topics:
        files[page.path] = _topic_page(model, page)
    for page in model.areas:
        files[page.path] = _area_page(model, page)
    for month in model.months:
        files[f"timeline/{month}.md"] = _month_page(model, month)
    return dict(sorted(files.items()))


def render_for_config(
    snapshot: KBSnapshot,
    config: dict[str, Any],
    stakes: list[tuple[str, list[Event]]] | None = None,
) -> dict[str, str]:
    """:func:`render` with the settings and profile from *config*."""
    profile, _ = resolve_profile(config)
    profile = profile or {}
    return render(
        snapshot,
        min_mentions=config.get("kb_min_mentions", 3),
        watch=list(profile.get("watch") or []),
        interests=list(profile.get("interests") or []),
        stakes=stakes,
    )

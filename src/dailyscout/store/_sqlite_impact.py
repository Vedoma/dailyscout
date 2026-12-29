# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The SQLite store's impact, coverage and scored-link tables (schema 8).

Impacts and what became of each marked article (ADR-0034), when the reader was
told (ADR-0035), what each run looked at (ADR-0036), and the links scored as
irrelevant (ADR-0035). Kept apart from :mod:`.sqlite`, which owns the file.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from dataclasses import asdict, fields, replace
from datetime import datetime, timedelta, timezone
from typing import Any

from ..models import (
    CHECK_OUTCOMES,
    Coverage,
    Impact,
    ImpactCheck,
    NewsArticle,
    SourceCheck,
)
from .base import ArticleStore, StoreError

#: How long a link scored as irrelevant is remembered (ADR-0035).
SCORED_DAYS = 30

IMPACT_SCHEMA = """
-- Impact on the reader's stakes (ADR-0034). `repeats` names an earlier impact
-- and is not a foreign key: once that one is pruned, the row must still read as
-- a repeat, or an old event would be told as new.
CREATE TABLE IF NOT EXISTS impacts (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    found_at  TEXT    NOT NULL,
    stake     TEXT    NOT NULL,
    level     TEXT    NOT NULL CHECK (level IN ('direct', 'possible')),
    confirmed INTEGER NOT NULL,
    effect    TEXT    NOT NULL,
    quote     TEXT,
    repeats   INTEGER,
    told_at   TEXT,
    told_by   TEXT    CHECK (told_by IN ('alert', 'digest'))
);

CREATE INDEX IF NOT EXISTS idx_impacts_found ON impacts(found_at);

CREATE TABLE IF NOT EXISTS impact_articles (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    impact_id INTEGER NOT NULL REFERENCES impacts(id) ON DELETE CASCADE,
    link      TEXT    NOT NULL,
    title     TEXT    NOT NULL,
    source    TEXT    NOT NULL,
    published TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_impact_articles ON impact_articles(impact_id);

-- What became of each article marked for a stake. `article` holds the whole
-- article, as JSON, only while it waits to be judged.
CREATE TABLE IF NOT EXISTS impact_checks (
    link       TEXT PRIMARY KEY,
    checked_at TEXT NOT NULL,
    stakes     TEXT NOT NULL,
    outcome    TEXT NOT NULL CHECK (outcome IN ('impact', 'aside', 'pending')),
    reason     TEXT NOT NULL,
    title      TEXT NOT NULL,
    source     TEXT NOT NULL,
    published  TEXT NOT NULL,
    article    TEXT
);

CREATE INDEX IF NOT EXISTS idx_impact_checks_at ON impact_checks(checked_at);

-- What each run looked at (ADR-0036): the counts and the sources, as JSON.
CREATE TABLE IF NOT EXISTS coverage (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    at      TEXT NOT NULL,
    counts  TEXT NOT NULL,
    sources TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_coverage_at ON coverage(at);

-- Links scored as irrelevant, with what they were judged by (ADR-0035).
CREATE TABLE IF NOT EXISTS scored_links (
    link        TEXT PRIMARY KEY,
    scored_at   TEXT NOT NULL,
    fingerprint TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_scored_at ON scored_links(scored_at);
"""


def utc_text(moment: datetime | None = None) -> str:
    """*moment* (now) as UTC ISO text, so stored times compare as strings."""
    return (moment or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()


def insert_delivered(
    connection: sqlite3.Connection, articles: list[NewsArticle], when: str
) -> None:
    """Insert one run and the *articles* it delivered, in the caller's transaction."""
    run_id = connection.execute(
        "INSERT INTO runs (delivered_at) VALUES (?)", (when,)
    ).lastrowid
    connection.executemany(
        """
        INSERT INTO delivered_articles (
            run_id, link, title, description, published, source, region,
            relevance_score, category, reasoning, summary, delivered_at, text
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                run_id,
                a.link,
                a.title,
                a.description,
                a.published,
                a.source,
                a.region,
                a.relevance_score,
                a.category,
                a.reasoning,
                a.summary,
                when,
                a.text,
            )
            for a in articles
        ],
    )


def _delivered(connection: sqlite3.Connection, link: str) -> bool:
    row = connection.execute(
        "SELECT 1 FROM delivered_articles WHERE link = ? AND link != '' LIMIT 1",
        (link,),
    ).fetchone()
    return row is not None


class SQLiteImpactStore(ArticleStore):
    """The impact half of :class:`.sqlite.SQLiteArticleStore`."""

    _path: str | None
    _connection: sqlite3.Connection | None

    def _require_connection(self) -> sqlite3.Connection:
        if self._connection is None:
            raise StoreError("The article store is not open.")
        return self._connection

    def supports_impact(self) -> bool:
        return True

    def record_impacts(
        self,
        impacts: list[Impact],
        checks: list[ImpactCheck],
        at: datetime | None = None,
    ) -> list[Impact]:
        when = utc_text(at)
        recorded = []
        try:
            with self._require_connection() as connection:
                for impact in impacts:
                    impact_id = connection.execute(
                        """
                        INSERT INTO impacts
                            (found_at, stake, level, confirmed, effect, quote, repeats)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            when,
                            impact.stake,
                            impact.level,
                            int(impact.confirmed),
                            impact.effect,
                            impact.quote,
                            impact.repeats,
                        ),
                    ).lastrowid
                    connection.executemany(
                        """
                        INSERT INTO impact_articles
                            (impact_id, link, title, source, published)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        [
                            (
                                impact_id,
                                a.link or "",
                                a.title or "",
                                a.source or "",
                                a.published or "",
                            )
                            for a in impact.articles
                        ],
                    )
                    if impact.replaces is not None:
                        # Untold, the possible impact becomes a report of this one.
                        connection.execute(
                            """
                            UPDATE impacts SET repeats = ?
                            WHERE (id = ? OR repeats = ?) AND (
                                SELECT told_at FROM impacts WHERE id = ?
                            ) IS NULL
                            """,
                            (impact_id, *[impact.replaces] * 3),
                        )
                    recorded.append(
                        replace(
                            impact, id=impact_id, found_at=datetime.fromisoformat(when)
                        )
                    )
                for check in checks:
                    if check.link:
                        _insert_check(connection, check, when)
        except sqlite3.Error as exc:
            raise StoreError(
                f"Could not record impacts in {self._path}: {exc}"
            ) from exc
        return recorded

    def impacts_between(
        self, start: datetime, end: datetime, stake: str | None = None
    ) -> list[Impact]:
        rows = self._require_connection().execute(
            """
            SELECT * FROM impacts WHERE found_at >= ? AND found_at < ?
            ORDER BY found_at DESC, id DESC
            """,
            (utc_text(start), utc_text(end)),
        )
        # Compared here, not in SQL, whose NOCASE folds only ASCII letters.
        wanted = [
            row
            for row in rows
            if stake is None or row["stake"].casefold() == stake.casefold()
        ]
        return self._impacts(wanted)

    def untold_impacts(self) -> list[Impact]:
        return self._impacts(
            self._require_connection().execute(
                """
                SELECT * FROM impacts WHERE told_at IS NULL AND repeats IS NULL
                ORDER BY found_at, id
                """
            )
        )

    def _impacts(self, rows: Iterable[sqlite3.Row]) -> list[Impact]:
        rows = list(rows)
        articles: dict[int, list[NewsArticle]] = {row["id"]: [] for row in rows}
        for row in self._require_connection().execute(
            """
            SELECT * FROM impact_articles
            WHERE impact_id IN (SELECT value FROM json_each(?)) ORDER BY id
            """,
            (json.dumps(list(articles)),),
        ):
            articles[row["impact_id"]].append(_brief_article(row))
        return [
            Impact(
                stake=row["stake"],
                level=row["level"],
                effect=row["effect"],
                articles=articles[row["id"]],
                quote=row["quote"],
                confirmed=bool(row["confirmed"]),
                repeats=row["repeats"],
                id=row["id"],
                found_at=datetime.fromisoformat(row["found_at"]),
                told_at=_moment(row["told_at"]),
                told_by=row["told_by"],
            )
            for row in rows
        ]

    def record_told(
        self,
        ids: list[int],
        by: str,
        articles: list[NewsArticle],
        at: datetime | None = None,
    ) -> None:
        when = utc_text(at)
        try:
            with self._require_connection() as connection:
                connection.execute(
                    """
                    UPDATE impacts SET told_at = ?, told_by = ?
                    WHERE told_at IS NULL
                      AND id IN (SELECT value FROM json_each(?))
                    """,
                    (when, by, json.dumps(ids)),
                )
                fresh = [a for a in articles if not _delivered(connection, a.link)]
                if fresh:
                    insert_delivered(connection, fresh, when)
        except sqlite3.Error as exc:
            raise StoreError(
                f"Could not record what the reader was told in {self._path}: {exc}"
            ) from exc

    def told_since(self, start: datetime, by: str = "alert") -> int:
        row = (
            self._require_connection()
            .execute(
                "SELECT COUNT(*) FROM impacts WHERE told_at >= ? AND told_by = ?",
                (utc_text(start), by),
            )
            .fetchone()
        )
        return int(row[0])

    def checks_between(
        self, start: datetime, end: datetime, outcome: str
    ) -> list[ImpactCheck]:
        if outcome not in CHECK_OUTCOMES:
            raise ValueError(f"Unknown outcome {outcome!r}")
        rows = self._require_connection().execute(
            """
            SELECT * FROM impact_checks
            WHERE checked_at >= ? AND checked_at < ? AND outcome = ?
            ORDER BY checked_at DESC, link
            """,
            (utc_text(start), utc_text(end), outcome),
        )
        return [_check(row) for row in rows]

    def pending_checks(self) -> list[ImpactCheck]:
        rows = self._require_connection().execute(
            """
            SELECT * FROM impact_checks WHERE outcome = 'pending'
            ORDER BY checked_at, link
            """
        )
        return [_check(row) for row in rows]

    def judged_links(self, links: list[str]) -> set[str]:
        rows = self._require_connection().execute(
            """
            SELECT link FROM impact_checks
            WHERE outcome != 'pending' AND link IN (SELECT value FROM json_each(?))
            """,
            (json.dumps(links),),
        )
        return {row["link"] for row in rows}

    def record_coverage(self, coverage: Coverage) -> None:
        counts = asdict(coverage)
        sources = counts.pop("sources")
        counts.pop("at")
        try:
            with self._require_connection() as connection:
                connection.execute(
                    "INSERT INTO coverage (at, counts, sources) VALUES (?, ?, ?)",
                    (utc_text(coverage.at), json.dumps(counts), json.dumps(sources)),
                )
        except sqlite3.Error as exc:
            raise StoreError(
                f"Could not record what was checked in {self._path}: {exc}"
            ) from exc

    def coverage_between(self, start: datetime, end: datetime) -> list[Coverage]:
        rows = self._require_connection().execute(
            "SELECT * FROM coverage WHERE at >= ? AND at < ? ORDER BY at, id",
            (utc_text(start), utc_text(end)),
        )
        return [
            Coverage(
                at=datetime.fromisoformat(row["at"]),
                sources=[SourceCheck(**s) for s in json.loads(row["sources"])],
                **json.loads(row["counts"]),
            )
            for row in rows
        ]

    def remember_scored(
        self, links: list[str], fingerprint: str, at: datetime | None = None
    ) -> None:
        moment = at or datetime.now(timezone.utc)
        try:
            with self._require_connection() as connection:
                connection.executemany(
                    """
                    INSERT INTO scored_links (link, scored_at, fingerprint)
                    VALUES (?, ?, ?)
                    ON CONFLICT (link) DO UPDATE SET
                        scored_at = excluded.scored_at,
                        fingerprint = excluded.fingerprint
                    """,
                    [(link, utc_text(moment), fingerprint) for link in links if link],
                )
                # Here, not only in prune: a store kept for years still forgets
                # these after SCORED_DAYS.
                connection.execute(
                    "DELETE FROM scored_links WHERE scored_at < ?",
                    (utc_text(moment - timedelta(days=SCORED_DAYS)),),
                )
        except sqlite3.Error as exc:
            raise StoreError(
                f"Could not remember scored links in {self._path}: {exc}"
            ) from exc

    def scored_links(self, links: list[str], fingerprint: str) -> set[str]:
        rows = self._require_connection().execute(
            """
            SELECT link FROM scored_links
            WHERE fingerprint = ? AND link IN (SELECT value FROM json_each(?))
            """,
            (fingerprint, json.dumps(links)),
        )
        return {row["link"] for row in rows}


def prune_impact(connection: sqlite3.Connection, older_than: str) -> None:
    """Delete every impact record older than *older_than*, in the caller's transaction."""
    connection.execute("DELETE FROM impacts WHERE found_at < ?", (older_than,))
    connection.execute("DELETE FROM impact_checks WHERE checked_at < ?", (older_than,))
    connection.execute("DELETE FROM coverage WHERE at < ?", (older_than,))
    connection.execute("DELETE FROM scored_links WHERE scored_at < ?", (older_than,))


def _insert_check(
    connection: sqlite3.Connection, check: ImpactCheck, when: str
) -> None:
    article = check.article
    pending = check.outcome == "pending" and article is not None
    # An article still waiting keeps the time it started to, so that trying it
    # again has an end.
    connection.execute(
        """
        INSERT INTO impact_checks
            (link, checked_at, stakes, outcome, reason, title, source, published,
             article)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (link) DO UPDATE SET
            checked_at = CASE
                WHEN outcome = 'pending' AND excluded.outcome = 'pending'
                THEN checked_at ELSE excluded.checked_at END,
            stakes = excluded.stakes, outcome = excluded.outcome,
            reason = excluded.reason, title = excluded.title,
            source = excluded.source, published = excluded.published,
            article = excluded.article
        """,
        (
            check.link,
            when,
            json.dumps(check.stakes),
            check.outcome,
            check.reason,
            (article.title or "") if article else "",
            (article.source or "") if article else "",
            (article.published or "") if article else "",
            json.dumps(asdict(article)) if pending and article else None,
        ),
    )


def _check(row: sqlite3.Row) -> ImpactCheck:
    return ImpactCheck(
        link=row["link"],
        stakes=json.loads(row["stakes"]),
        outcome=row["outcome"],
        reason=row["reason"],
        article=(
            _whole_article(json.loads(row["article"]))
            if row["article"]
            else _brief_article(row)
        ),
        checked_at=datetime.fromisoformat(row["checked_at"]),
    )


def _whole_article(stored: dict[str, Any]) -> NewsArticle:
    """The article as stored, ignoring any field a later version has dropped."""
    known = {f.name for f in fields(NewsArticle)}
    return NewsArticle(**{k: v for k, v in stored.items() if k in known})


def _brief_article(row: sqlite3.Row) -> NewsArticle:
    return NewsArticle(
        title=row["title"],
        link=row["link"],
        description="",
        published=row["published"],
        source=row["source"],
        region="",
    )


def _moment(text: str | None) -> datetime | None:
    return datetime.fromisoformat(text) if text else None

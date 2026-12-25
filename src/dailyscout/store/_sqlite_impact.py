# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The SQLite store's impact, coverage and scored-link tables (schema 8).

Impacts and what became of each marked article (ADR-0034), when the reader was
told (ADR-0035), what each run looked at (ADR-0036), and the links scored as
irrelevant (ADR-0035). Kept apart from :mod:`.sqlite`, which owns the file.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from ..models import (
    NewsArticle,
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


class SQLiteImpactStore(ArticleStore):
    """The impact half of :class:`.sqlite.SQLiteArticleStore`."""

    _path: str | None
    _connection: sqlite3.Connection | None

    def _require_connection(self) -> sqlite3.Connection:
        if self._connection is None:
            raise StoreError("The article store is not open.")
        return self._connection


def prune_impact(connection: sqlite3.Connection, older_than: str) -> None:
    """Delete every impact record older than *older_than*, in the caller's transaction."""
    connection.execute("DELETE FROM impacts WHERE found_at < ?", (older_than,))
    connection.execute("DELETE FROM impact_checks WHERE checked_at < ?", (older_than,))
    connection.execute("DELETE FROM coverage WHERE at < ?", (older_than,))
    connection.execute("DELETE FROM scored_links WHERE scored_at < ?", (older_than,))

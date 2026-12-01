# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""SQLite article store (ADR-0011).

Chosen because it adds no runtime dependency, keeps the user's data in a single
file they can copy, delete or open with any SQLite tool, and gives real indexes
and transactions — where a flat file degrades exactly as history accumulates,
which is the point of having it.

The schema version is written from the first release so a later change has
somewhere to stand.  Version 2 adds the knowledge-base tables (ADR-0023); a
version-1 file is migrated in place by creating them, since nothing existing
changes.  No general migration framework exists: one additive step does not
justify one.
"""

from __future__ import annotations

import logging
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..models import NewsArticle
from .base import (
    ArticleStore,
    KBBuild,
    KBCitation,
    KBMention,
    KBPending,
    KBSnapshot,
    StoreError,
)

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 2

# Versions this build can open, migrating them to SCHEMA_VERSION.
_MIGRATABLE = {1}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    delivered_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS delivered_articles (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    link            TEXT    NOT NULL,
    title           TEXT    NOT NULL,
    description     TEXT,
    published       TEXT,
    source          TEXT,
    region          TEXT,
    relevance_score INTEGER,
    category        TEXT,
    reasoning       TEXT,
    summary         TEXT,
    delivered_at    TEXT    NOT NULL
);

-- Keeps "have I delivered this link?" constant-time as history grows.
CREATE INDEX IF NOT EXISTS idx_delivered_link ON delivered_articles(link);
-- Serves both pruning and the M2 read path.
CREATE INDEX IF NOT EXISTS idx_delivered_at ON delivered_articles(delivered_at);

-- The knowledge base (ADR-0023). Never pruned by retention_days, so what it
-- cites outlives delivered history.
CREATE TABLE IF NOT EXISTS kb_builds (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    finished_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS kb_citations (
    link         TEXT PRIMARY KEY,
    title        TEXT NOT NULL,
    source       TEXT NOT NULL,
    published    TEXT NOT NULL,
    delivered_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS kb_extracted (
    link     TEXT PRIMARY KEY,
    build_id INTEGER NOT NULL REFERENCES kb_builds(id)
);

CREATE TABLE IF NOT EXISTS kb_mentions (
    link      TEXT    NOT NULL,
    kind      TEXT    NOT NULL CHECK (kind IN ('organisation', 'theme')),
    name      TEXT    NOT NULL,
    statement TEXT    NOT NULL,
    build_id  INTEGER NOT NULL REFERENCES kb_builds(id),
    UNIQUE (link, kind, name)
);
"""


def default_store_path() -> str:
    """Return the default store location for this platform.

    Honours ``XDG_DATA_HOME`` where set, so the file lands somewhere a user
    already expects application data — not in the working directory, and not
    beside the installed package.
    """
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(
        os.path.expanduser("~"), ".local", "share"
    )
    return os.path.join(base, "dailyscout", "articles.db")


class SQLiteArticleStore(ArticleStore):
    """Single-file article store."""

    def __init__(self, path: str | None = None) -> None:
        self._path = path
        self._connection: sqlite3.Connection | None = None

    @property
    def path(self) -> str:
        return self._path or default_store_path()

    def open(self, config: dict[str, Any]) -> None:
        """Create the store if absent and verify it is usable.

        Raises:
            StoreError: naming the path, so a storage problem is legible as one
                rather than surfacing later as missing deduplication.
        """
        if self._path is None:
            self._path = config.get("store_path") or default_store_path()

        try:
            Path(self._path).parent.mkdir(parents=True, exist_ok=True)
            self._connection = sqlite3.connect(self._path)
            self._connection.row_factory = sqlite3.Row
            self._connection.execute("PRAGMA foreign_keys = ON")
            with self._connection:
                self._connection.executescript(_SCHEMA)
                row = self._connection.execute(
                    "SELECT version FROM schema_version"
                ).fetchone()
                if row is None:
                    self._connection.execute(
                        "INSERT INTO schema_version (version) VALUES (?)",
                        (SCHEMA_VERSION,),
                    )
                elif row["version"] in _MIGRATABLE:
                    # The script above has created the kb_* tables; existing
                    # rows are untouched.
                    self._connection.execute(
                        "UPDATE schema_version SET version = ?", (SCHEMA_VERSION,)
                    )
                    logger.info(
                        "Migrated %s from schema version %d to %d.",
                        self._path,
                        row["version"],
                        SCHEMA_VERSION,
                    )
                elif row["version"] != SCHEMA_VERSION:
                    raise StoreError(
                        f"{self._path} was written by schema version "
                        f"{row['version']}, but this build expects "
                        f"{SCHEMA_VERSION}."
                    )
        except StoreError:
            raise
        except (sqlite3.Error, OSError) as exc:
            raise StoreError(
                f"Cannot use the article store at {self._path}: {exc}"
            ) from exc

    def _require_connection(self) -> sqlite3.Connection:
        if self._connection is None:
            raise StoreError("The article store is not open.")
        return self._connection

    def has_delivered(self, link: str) -> bool:
        if not link:
            # An entry with no link cannot be identified across runs; treating it
            # as unseen risks a duplicate, which is the lesser harm.
            return False
        row = (
            self._require_connection()
            .execute("SELECT 1 FROM delivered_articles WHERE link = ? LIMIT 1", (link,))
            .fetchone()
        )
        return row is not None

    def record_delivery(self, articles: list[NewsArticle]) -> None:
        if not articles:
            return
        connection = self._require_connection()
        now = datetime.now(timezone.utc).isoformat()
        try:
            with connection:
                cursor = connection.execute(
                    "INSERT INTO runs (delivered_at) VALUES (?)", (now,)
                )
                run_id = cursor.lastrowid
                connection.executemany(
                    """
                    INSERT INTO delivered_articles (
                        run_id, link, title, description, published, source,
                        region, relevance_score, category, reasoning, summary,
                        delivered_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                            now,
                        )
                        for a in articles
                    ],
                )
        except sqlite3.Error as exc:
            raise StoreError(
                f"Could not record delivery in {self._path}: {exc}"
            ) from exc

    def delivered_between(self, start: datetime, end: datetime) -> list[NewsArticle]:
        rows = (
            self._require_connection()
            .execute(
                """
            SELECT * FROM delivered_articles
            WHERE delivered_at >= ? AND delivered_at < ?
            ORDER BY relevance_score DESC, delivered_at DESC
            """,
                (start.isoformat(), end.isoformat()),
            )
            .fetchall()
        )
        return [_article(row) for row in rows]

    def prune(self, older_than: datetime) -> int:
        connection = self._require_connection()
        with connection:
            cursor = connection.execute(
                "DELETE FROM delivered_articles WHERE delivered_at < ?",
                (older_than.isoformat(),),
            )
            removed = cursor.rowcount or 0
            # Runs left with no articles carry no information.
            connection.execute(
                """
                DELETE FROM runs
                WHERE id NOT IN (SELECT DISTINCT run_id FROM delivered_articles)
                """
            )
        return removed

    def kb_pending(self, limit: int) -> list[KBPending]:
        rows = (
            self._require_connection()
            .execute(
                """
            SELECT d.* FROM delivered_articles AS d
            WHERE d.link != ''
              AND d.link NOT IN (SELECT link FROM kb_extracted)
              AND d.id = (
                  SELECT MIN(e.id) FROM delivered_articles AS e WHERE e.link = d.link
              )
            ORDER BY d.delivered_at, d.id
            LIMIT ?
            """,
                (limit,),
            )
            .fetchall()
        )
        return [
            KBPending(article=_article(row), delivered_at=row["delivered_at"])
            for row in rows
        ]

    def kb_pending_count(self) -> int:
        row = (
            self._require_connection()
            .execute(
                """
            SELECT COUNT(DISTINCT link) FROM delivered_articles
            WHERE link != '' AND link NOT IN (SELECT link FROM kb_extracted)
            """
            )
            .fetchone()
        )
        return int(row[0])

    def kb_record_build(
        self,
        finished_at: str,
        extracted: list[KBPending],
        mentions: list[KBMention],
    ) -> int | None:
        if not extracted:
            return None
        connection = self._require_connection()
        try:
            with connection:
                cursor = connection.execute(
                    "INSERT INTO kb_builds (finished_at) VALUES (?)", (finished_at,)
                )
                build_id = cursor.lastrowid
                citations = [pending.citation() for pending in extracted]
                connection.executemany(
                    """
                    INSERT INTO kb_citations
                        (link, title, source, published, delivered_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT (link) DO NOTHING
                    """,
                    [
                        (c.link, c.title, c.source, c.published, c.delivered_at)
                        for c in citations
                    ],
                )
                connection.executemany(
                    "INSERT INTO kb_extracted (link, build_id) VALUES (?, ?)"
                    " ON CONFLICT (link) DO NOTHING",
                    [(c.link, build_id) for c in citations],
                )
                connection.executemany(
                    """
                    INSERT INTO kb_mentions
                        (link, kind, name, statement, build_id)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT (link, kind, name) DO NOTHING
                    """,
                    [(m.link, m.kind, m.name, m.statement, build_id) for m in mentions],
                )
        except sqlite3.Error as exc:
            raise StoreError(
                f"Could not record the knowledge-base build in {self._path}: {exc}"
            ) from exc
        return build_id

    def kb_snapshot(self) -> KBSnapshot:
        connection = self._require_connection()
        citations = [
            KBCitation(
                link=row["link"],
                title=row["title"],
                source=row["source"],
                published=row["published"],
                delivered_at=row["delivered_at"],
                build_id=row["build_id"],
            )
            for row in connection.execute(
                """
                SELECT c.*, e.build_id FROM kb_citations AS c
                LEFT JOIN kb_extracted AS e ON e.link = c.link
                ORDER BY c.link
                """
            )
        ]
        mentions = [
            KBMention(
                link=row["link"],
                kind=row["kind"],
                name=row["name"],
                statement=row["statement"],
                build_id=row["build_id"],
            )
            for row in connection.execute(
                "SELECT * FROM kb_mentions ORDER BY build_id, link, kind, name"
            )
        ]
        builds = [
            KBBuild(id=row["id"], finished_at=row["finished_at"])
            for row in connection.execute("SELECT * FROM kb_builds ORDER BY id")
        ]
        return KBSnapshot(citations=citations, mentions=mentions, builds=builds)

    def kb_article_texts(
        self, links: list[str]
    ) -> dict[str, tuple[str | None, str | None]]:
        connection = self._require_connection()
        texts: dict[str, tuple[str | None, str | None]] = {}
        unique = sorted(set(links))
        # Chunked to stay well inside SQLite's limit on bound parameters.
        for start in range(0, len(unique), 500):
            chunk = unique[start : start + 500]
            marks = ", ".join("?" * len(chunk))
            for row in connection.execute(
                f"""
                SELECT d.link, d.summary, d.reasoning FROM delivered_articles AS d
                WHERE d.link IN ({marks})
                  AND d.id = (
                      SELECT MAX(e.id) FROM delivered_articles AS e
                      WHERE e.link = d.link
                  )
                """,  # noqa: S608 - only placeholders are interpolated
                chunk,
            ):
                texts[row["link"]] = (row["summary"], row["reasoning"])
        return texts

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None


def _article(row: sqlite3.Row) -> NewsArticle:
    return NewsArticle(
        title=row["title"],
        link=row["link"],
        description=row["description"] or "",
        published=row["published"] or "",
        source=row["source"] or "",
        region=row["region"] or "",
        relevance_score=row["relevance_score"] or 0,
        category=row["category"],
        reasoning=row["reasoning"],
        summary=row["summary"],
    )

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""SQLite article store (ADR-0011).

Chosen because it adds no runtime dependency, keeps the user's data in a single
file they can copy, delete or open with any SQLite tool, and gives real indexes
and transactions — where a flat file degrades exactly as history accumulates,
which is the point of having it.

The schema version is written from the first release so a later change has
somewhere to stand.  Each version only adds tables, so migrating means creating
them, plus one backfill:

- version 2 adds the knowledge-base tables (ADR-0023);
- version 3 adds collected articles and the delivery log (ADR-0025), and
  backfills the log from the runs already recorded;
- version 4 adds the usage ledger (ADR-0026);
- version 5 adds a ``text`` column to delivered and collected articles
  (ADR-0027), the first step that alters an existing table;
- version 6 adds a ``kind`` and a ``unit`` to the usage ledger, so a paid
  source's units sit beside models' tokens (ADR-0028).

No general migration framework exists: additive steps do not justify one.
"""

from __future__ import annotations

import json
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
    UsageEntry,
)

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 7

# Versions this build can open, migrating them to SCHEMA_VERSION.
_MIGRATABLE = {1, 2, 3, 4, 5, 6}

# Columns added to tables that already existed, by the version that added
# them; CREATE TABLE IF NOT EXISTS cannot add a column to an existing table.
_ADDED_COLUMNS = {
    "delivered_articles": [("text", "TEXT")],
    "collected_articles": [
        ("text", "TEXT"),
        ("kept_only", "INTEGER NOT NULL DEFAULT 0"),
    ],
    "kb_citations": [
        ("region", "TEXT NOT NULL DEFAULT ''"),
        ("delivered", "INTEGER NOT NULL DEFAULT 1"),
    ],
    "usage_ledger": [
        ("kind", "TEXT NOT NULL DEFAULT 'model'"),
        ("unit", "TEXT NOT NULL DEFAULT ''"),
    ],
}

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
    delivered_at    TEXT    NOT NULL,
    text            TEXT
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
    delivered_at TEXT NOT NULL,
    region       TEXT NOT NULL DEFAULT '',
    -- 0 for an article kept but never delivered (ADR-0031)
    delivered    INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS kb_extracted (
    link     TEXT PRIMARY KEY,
    build_id INTEGER NOT NULL REFERENCES kb_builds(id)
);

CREATE TABLE IF NOT EXISTS kb_mentions (
    link      TEXT    NOT NULL,
    kind      TEXT    NOT NULL
              CHECK (kind IN ('organisation', 'theme', 'topic', 'place')),
    name      TEXT    NOT NULL,
    statement TEXT    NOT NULL,
    build_id  INTEGER NOT NULL REFERENCES kb_builds(id),
    UNIQUE (link, kind, name)
);

-- Collection and scheduled delivery (ADR-0025). Collected articles are what a
-- weekly or monthly run scored and summarised; a delivery takes from them.
CREATE TABLE IF NOT EXISTS collected_articles (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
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
    collected_at    TEXT    NOT NULL,
    text            TEXT,
    -- 1 for an article kept for the knowledge base only (ADR-0031): never
    -- delivered, never reported
    kept_only       INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_collected_link ON collected_articles(link);
CREATE INDEX IF NOT EXISTS idx_collected_at ON collected_articles(collected_at);

-- Every delivery, including an empty one that closed a period with nothing to
-- send. Pruning keeps the latest, so a schedule never forgets its last one.
CREATE TABLE IF NOT EXISTS deliveries (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    delivered_at TEXT    NOT NULL,
    articles     INTEGER NOT NULL
);

-- The usage ledger (ADR-0026): tokens per command and model, costed when read.
CREATE TABLE IF NOT EXISTS usage_ledger (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_at          TEXT    NOT NULL,
    command              TEXT    NOT NULL,
    model                TEXT    NOT NULL,
    calls                INTEGER NOT NULL,
    input_tokens         INTEGER NOT NULL,
    output_tokens        INTEGER NOT NULL,
    calls_without_counts INTEGER NOT NULL,
    kind                 TEXT    NOT NULL DEFAULT 'model',
    unit                 TEXT    NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_usage_at ON usage_ledger(recorded_at);
"""

# The delivery log of a store older than version 3, rebuilt from its runs.
_BACKFILL_DELIVERIES = """
INSERT INTO deliveries (delivered_at, articles)
SELECT r.delivered_at, COUNT(d.id) FROM runs AS r
LEFT JOIN delivered_articles AS d ON d.run_id = r.id
GROUP BY r.id ORDER BY r.delivered_at, r.id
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
                    # The script above has created the new tables; existing
                    # rows are untouched.
                    if row["version"] < 3:
                        self._connection.execute(_BACKFILL_DELIVERIES)
                    _add_missing_columns(self._connection)
                    _widen_mention_kinds(self._connection)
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
                connection.execute(
                    "INSERT INTO deliveries (delivered_at, articles) VALUES (?, ?)",
                    (now, len(articles)),
                )
                connection.executemany(
                    """
                    INSERT INTO delivered_articles (
                        run_id, link, title, description, published, source,
                        region, relevance_score, category, reasoning, summary,
                        delivered_at, text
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
                            now,
                            a.text,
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
            removed += (
                connection.execute(
                    "DELETE FROM collected_articles WHERE collected_at < ?",
                    (older_than.isoformat(),),
                ).rowcount
                or 0
            )
            # Usage is housekeeping, not an article: pruned, not counted.
            connection.execute(
                "DELETE FROM usage_ledger WHERE recorded_at < ?",
                (older_than.isoformat(),),
            )
            # The latest delivery is kept whatever its age: forgetting it would
            # make a scheduled delivery due again at once.
            connection.execute(
                """
                DELETE FROM deliveries
                WHERE delivered_at < ?
                  AND id != (SELECT MAX(id) FROM deliveries)
                """,
                (older_than.isoformat(),),
            )
        return removed

    def supports_collection(self) -> bool:
        return True

    def record_collection(
        self, articles: list[NewsArticle], at: datetime | None = None
    ) -> None:
        if not articles:
            return
        when = _utc(at or datetime.now(timezone.utc))
        try:
            with self._require_connection() as connection:
                connection.executemany(
                    """
                    INSERT INTO collected_articles (
                        link, title, description, published, source, region,
                        relevance_score, category, reasoning, summary,
                        collected_at, text
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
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
        except sqlite3.Error as exc:
            raise StoreError(
                f"Could not record collected articles in {self._path}: {exc}"
            ) from exc

    def has_collected(self, link: str) -> bool:
        if not link:
            return False
        row = (
            self._require_connection()
            .execute(
                "SELECT 1 FROM collected_articles WHERE link = ? AND kept_only = 0 LIMIT 1",
                (link,),
            )
            .fetchone()
        )
        return row is not None

    def record_kept(
        self, articles: list[NewsArticle], at: datetime | None = None
    ) -> None:
        if not articles:
            return
        when = _utc(at or datetime.now(timezone.utc))
        try:
            with self._require_connection() as connection:
                for a in articles:
                    if not a.link:
                        continue
                    connection.execute(
                        """
                        INSERT INTO collected_articles (
                            link, title, description, published, source, region,
                            relevance_score, category, reasoning, summary,
                            collected_at, text, kept_only
                        )
                        SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, 1
                        WHERE NOT EXISTS (
                            SELECT 1 FROM collected_articles WHERE link = ?
                        ) AND NOT EXISTS (
                            SELECT 1 FROM delivered_articles WHERE link = ?
                        )
                        """,
                        (
                            a.link,
                            a.title,
                            a.description,
                            a.published,
                            a.source,
                            a.region,
                            a.relevance_score,
                            a.category,
                            a.reasoning,
                            when,
                            a.text,
                            a.link,
                            a.link,
                        ),
                    )
        except sqlite3.Error as exc:
            raise StoreError(
                f"Could not keep articles for the knowledge base in {self._path}: {exc}"
            ) from exc

    def collected_since(self, start: datetime) -> list[NewsArticle]:
        rows = (
            self._require_connection()
            .execute(
                """
            SELECT * FROM collected_articles AS c
            WHERE c.collected_at > ?
              AND c.kept_only = 0
              AND c.link NOT IN (SELECT link FROM delivered_articles)
              AND c.id = (
                  SELECT MIN(e.id) FROM collected_articles AS e
                  WHERE e.link = c.link AND e.kept_only = 0
              )
            ORDER BY c.relevance_score DESC, c.collected_at, c.link
            """,
                (_utc(start),),
            )
            .fetchall()
        )
        return [_article(row) for row in rows]

    def collected_between(self, start: datetime, end: datetime) -> list[NewsArticle]:
        rows = (
            self._require_connection()
            .execute(
                """
            SELECT * FROM collected_articles
            WHERE collected_at >= ? AND collected_at < ? AND kept_only = 0
            ORDER BY relevance_score DESC, collected_at DESC
            """,
                (_utc(start), _utc(end)),
            )
            .fetchall()
        )
        return [_article(row) for row in rows]

    def last_delivery_at(self) -> datetime | None:
        row = (
            self._require_connection()
            .execute("SELECT MAX(delivered_at) FROM deliveries")
            .fetchone()
        )
        return datetime.fromisoformat(row[0]) if row[0] else None

    def record_usage(
        self, command: str, usage: dict[str, Any], at: datetime | None = None
    ) -> None:
        if not usage:
            return
        when = _utc(at or datetime.now(timezone.utc))
        try:
            with self._require_connection() as connection:
                connection.executemany(
                    """
                    INSERT INTO usage_ledger (
                        recorded_at, command, model, calls, input_tokens,
                        output_tokens, calls_without_counts
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            when,
                            command,
                            model,
                            used.calls,
                            used.input_tokens,
                            used.output_tokens,
                            used.calls_without_counts,
                        )
                        for model, used in usage.items()
                    ],
                )
        except sqlite3.Error as exc:
            raise StoreError(f"Could not keep usage in {self._path}: {exc}") from exc

    def record_source_usage(
        self,
        command: str,
        source: str,
        units: dict[str, int],
        at: datetime | None = None,
    ) -> None:
        if not units:
            return
        when = _utc(at or datetime.now(timezone.utc))
        try:
            with self._require_connection() as connection:
                connection.executemany(
                    """
                    INSERT INTO usage_ledger (
                        recorded_at, command, model, calls, input_tokens,
                        output_tokens, calls_without_counts, kind, unit
                    ) VALUES (?, ?, ?, ?, 0, 0, 0, 'source', ?)
                    """,
                    [
                        (when, command, source, count, unit)
                        for unit, count in units.items()
                    ],
                )
        except sqlite3.Error as exc:
            raise StoreError(f"Could not keep usage in {self._path}: {exc}") from exc

    def usage_between(self, start: datetime, end: datetime) -> list[UsageEntry]:
        rows = (
            self._require_connection()
            .execute(
                """
            SELECT * FROM usage_ledger
            WHERE recorded_at >= ? AND recorded_at < ?
            ORDER BY recorded_at, id
            """,
                (_utc(start), _utc(end)),
            )
            .fetchall()
        )
        return [
            UsageEntry(
                recorded_at=datetime.fromisoformat(row["recorded_at"]),
                command=row["command"],
                model=row["model"],
                calls=row["calls"],
                input_tokens=row["input_tokens"],
                output_tokens=row["output_tokens"],
                calls_without_counts=row["calls_without_counts"],
                kind=row["kind"],
                unit=row["unit"],
            )
            for row in rows
        ]

    def record_empty_delivery(self, at: datetime | None = None) -> None:
        when = _utc(at or datetime.now(timezone.utc))
        try:
            with self._require_connection() as connection:
                connection.execute(
                    "INSERT INTO deliveries (delivered_at, articles) VALUES (?, 0)",
                    (when,),
                )
        except sqlite3.Error as exc:
            raise StoreError(
                f"Could not record an empty delivery in {self._path}: {exc}"
            ) from exc

    def kb_pending(self, limit: int, scope: str = "delivered") -> list[KBPending]:
        connection = self._require_connection()
        delivered = connection.execute(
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
        ).fetchall()
        pending = [
            KBPending(article=_article(row), delivered_at=row["delivered_at"])
            for row in delivered
        ]
        if scope != "kept":
            return pending
        # Collected and kept articles never delivered (ADR-0031): the earliest
        # copy of each link, merged with the delivered ones by time.
        kept = connection.execute(
            """
            SELECT c.* FROM collected_articles AS c
            WHERE c.link != ''
              AND c.link NOT IN (SELECT link FROM kb_extracted)
              AND c.link NOT IN (SELECT link FROM delivered_articles)
              AND c.id = (
                  SELECT MIN(e.id) FROM collected_articles AS e WHERE e.link = c.link
              )
            ORDER BY c.collected_at, c.id
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        pending += [
            KBPending(
                article=_article(row),
                delivered_at=row["collected_at"],
                delivered=False,
            )
            for row in kept
        ]
        pending.sort(key=lambda p: datetime.fromisoformat(p.delivered_at))
        return pending[:limit]

    def kb_pending_count(self, scope: str = "delivered") -> int:
        connection = self._require_connection()
        query = """
            SELECT COUNT(DISTINCT link) FROM delivered_articles
            WHERE link != '' AND link NOT IN (SELECT link FROM kb_extracted)
            """
        if scope == "kept":
            query = """
            SELECT COUNT(*) FROM (
                SELECT link FROM delivered_articles
                UNION
                SELECT link FROM collected_articles
            )
            WHERE link != '' AND link NOT IN (SELECT link FROM kb_extracted)
            """
        return int(connection.execute(query).fetchone()[0])

    def kb_sync_delivered(self) -> int:
        try:
            with self._require_connection() as connection:
                cursor = connection.execute(
                    """
                    UPDATE kb_citations SET delivered = 1
                    WHERE delivered = 0
                      AND link IN (SELECT link FROM delivered_articles)
                    """
                )
        except sqlite3.Error as exc:
            raise StoreError(
                f"Could not update the knowledge base in {self._path}: {exc}"
            ) from exc
        return cursor.rowcount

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
                        (link, title, source, published, delivered_at, region,
                         delivered)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT (link) DO NOTHING
                    """,
                    [
                        (
                            c.link,
                            c.title,
                            c.source,
                            c.published,
                            c.delivered_at,
                            c.region or "",
                            1 if c.delivered else 0,
                        )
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
                region=row["region"],
                delivered=bool(row["delivered"]),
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
        # The links travel as one JSON parameter, so any number fits in a
        # single query with nothing interpolated into the SQL.
        wanted = json.dumps(sorted(set(links)))
        connection = self._require_connection()
        rows = connection.execute(
            """
            SELECT d.link, d.summary, d.reasoning FROM delivered_articles AS d
            WHERE d.link IN (SELECT value FROM json_each(?))
              AND d.id = (
                  SELECT MAX(e.id) FROM delivered_articles AS e WHERE e.link = d.link
              )
            """,
            (wanted,),
        ).fetchall()
        texts = {row["link"]: (row["summary"], row["reasoning"]) for row in rows}
        # Collected or kept, never delivered (ADR-0031): a kept article has no
        # summary, so its feed snippet stands in.
        rows = connection.execute(
            """
            SELECT c.link, COALESCE(NULLIF(c.summary, ''), NULLIF(c.description, ''))
                       AS summary,
                   c.reasoning
            FROM collected_articles AS c
            WHERE c.link IN (SELECT value FROM json_each(?))
              AND c.id = (
                  SELECT MAX(e.id) FROM collected_articles AS e WHERE e.link = c.link
              )
            """,
            (wanted,),
        ).fetchall()
        for row in rows:
            texts.setdefault(row["link"], (row["summary"], row["reasoning"]))
        return texts

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None


def _add_missing_columns(connection: sqlite3.Connection) -> None:
    """Add every column of ``_ADDED_COLUMNS`` an older table lacks."""
    for table, columns in _ADDED_COLUMNS.items():
        existing = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
        for name, kind in columns:
            if name not in existing:
                # Names come from the fixed table above, never from input.
                connection.execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")  # nosec B608


def _widen_mention_kinds(connection: sqlite3.Connection) -> None:
    """Rebuild a ``kb_mentions`` whose ``CHECK`` predates topics and places.

    SQLite cannot alter a constraint, so the table is copied into one with the
    current definition, inside the caller's transaction (ADR-0031).
    """
    row = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'kb_mentions'"
    ).fetchone()
    if row is None or "'topic'" in row[0]:
        return
    connection.execute("ALTER TABLE kb_mentions RENAME TO kb_mentions_v6")
    definition = _SCHEMA[_SCHEMA.index("CREATE TABLE IF NOT EXISTS kb_mentions") :]
    connection.execute(definition[: definition.index(";")])
    connection.execute(
        "INSERT INTO kb_mentions (link, kind, name, statement, build_id) "
        "SELECT link, kind, name, statement, build_id FROM kb_mentions_v6"
    )
    connection.execute("DROP TABLE kb_mentions_v6")


def read_last_delivery(path: str) -> datetime | None:
    """The latest delivery recorded in the store at *path*, read-only.

    For ``dailyscout check``, which must create nothing: a missing file means
    no delivery yet, and the file is opened read-only, so no table is added
    and nothing is migrated. A store older than version 3 has no delivery log,
    so its runs are read instead.

    Raises:
        StoreError: If the file exists but cannot be read.
    """
    if not Path(path).is_file():
        return None
    try:
        connection = sqlite3.connect(f"{Path(path).as_uri()}?mode=ro", uri=True)
        try:
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            if "deliveries" in tables:
                query = "SELECT MAX(delivered_at) FROM deliveries"
            elif "runs" in tables:
                query = "SELECT MAX(delivered_at) FROM runs"
            else:
                return None
            row = connection.execute(query).fetchone()
        finally:
            connection.close()
    except sqlite3.Error as exc:
        raise StoreError(f"Cannot read the article store at {path}: {exc}") from exc
    return datetime.fromisoformat(row[0]) if row and row[0] else None


def _utc(moment: datetime) -> str:
    """*moment* as UTC ISO text, so stored times compare correctly as strings."""
    return moment.astimezone(timezone.utc).isoformat()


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
        text=row["text"] if "text" in row.keys() else None,
    )

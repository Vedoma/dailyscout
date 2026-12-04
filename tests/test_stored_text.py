# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Article text is kept, for a year by default (TASK-070, ADR-0027, @AC-pub-11)."""

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from src.dailyscout.config import _DEFAULT_CONFIG
from src.dailyscout.models import NewsArticle
from src.dailyscout.store.sqlite import SCHEMA_VERSION, SQLiteArticleStore

T0 = datetime.now(timezone.utc)


def _article(n: int, text: str | None) -> NewsArticle:
    return NewsArticle(
        title=f"Story {n}", link=f"https://ex.com/{n}", description="", published="",
        source="Wire", region="", relevance_score=5, category="Tech", text=text,
    )


@pytest.fixture()
def store(tmp_path):
    store = SQLiteArticleStore(path=str(tmp_path / "s.db"))
    store.open({})
    yield store
    store.close()


def test_delivered_articles_keep_their_text(store) -> None:
    store.record_delivery([_article(1, "Full post.\n\nSecond paragraph."), _article(2, None)])

    found = store.delivered_between(T0 - timedelta(minutes=1), T0 + timedelta(minutes=5))

    assert {a.link: a.text for a in found} == {
        "https://ex.com/1": "Full post.\n\nSecond paragraph.",
        "https://ex.com/2": None,
    }


def test_collected_articles_keep_their_text(store) -> None:
    store.record_collection([_article(3, "Collected text.")], at=T0)

    [article] = store.collected_since(T0 - timedelta(seconds=1))

    assert article.text == "Collected text."


def test_text_is_pruned_with_its_article(store) -> None:
    store.record_collection([_article(4, "Old.")], at=T0 - timedelta(days=400))

    store.prune(T0 - timedelta(days=365))

    assert store.collected_between(T0 - timedelta(days=500), T0) == []


def test_retention_defaults_to_a_year() -> None:
    assert _DEFAULT_CONFIG["retention_days"] == 365


_V4 = """
CREATE TABLE schema_version (version INTEGER NOT NULL);
INSERT INTO schema_version VALUES (4);
CREATE TABLE runs (id INTEGER PRIMARY KEY AUTOINCREMENT, delivered_at TEXT NOT NULL);
CREATE TABLE delivered_articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    link TEXT NOT NULL, title TEXT NOT NULL, description TEXT, published TEXT,
    source TEXT, region TEXT, relevance_score INTEGER, category TEXT,
    reasoning TEXT, summary TEXT, delivered_at TEXT NOT NULL
);
CREATE TABLE collected_articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    link TEXT NOT NULL, title TEXT NOT NULL, description TEXT, published TEXT,
    source TEXT, region TEXT, relevance_score INTEGER, category TEXT,
    reasoning TEXT, summary TEXT, collected_at TEXT NOT NULL
);
INSERT INTO runs (delivered_at) VALUES ('2026-11-01T08:00:00+00:00');
INSERT INTO delivered_articles (run_id, link, title, delivered_at)
VALUES (1, 'https://ex.com/old', 'Old', '2026-11-01T08:00:00+00:00');
"""


def test_a_version_four_store_gains_the_column(tmp_path) -> None:
    path = tmp_path / "v4.db"
    connection = sqlite3.connect(path)
    connection.executescript(_V4)
    connection.close()

    store = SQLiteArticleStore(path=str(path))
    store.open({})

    assert SCHEMA_VERSION >= 5
    [old] = store.delivered_between(
        datetime(2026, 10, 1, tzinfo=timezone.utc), datetime(2026, 12, 1, tzinfo=timezone.utc)
    )
    assert old.title == "Old" and old.text is None
    store.record_collection([_article(5, "New text.")], at=T0)
    assert store.collected_since(T0 - timedelta(seconds=1))[0].text == "New text."
    store.close()

    # Opening again migrates nothing twice.
    store = SQLiteArticleStore(path=str(path))
    store.open({})
    store.close()


def test_adr_0017_records_that_its_storage_clause_is_superseded() -> None:
    with open("docs/adr/0017-article-text.md") as handle:
        assert "superseded by ADR-0027" in handle.read()

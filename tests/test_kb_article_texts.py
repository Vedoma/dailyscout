# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Stored summaries and reasons by link (TASK-046, ADR-0024)."""

from datetime import datetime, timedelta, timezone

import pytest

from src.dailyscout.models import NewsArticle
from src.dailyscout.store.base import ArticleStore
from src.dailyscout.store.sqlite import SCHEMA_VERSION, SQLiteArticleStore


def _article(name: str, summary: str | None = None) -> NewsArticle:
    return NewsArticle(
        title=name.title(),
        link=f"https://ex.com/{name}",
        description="",
        published="2026-10-01",
        source="Wire",
        region="EMEA",
        summary=summary if summary is not None else f"Summary of {name}",
        reasoning=f"Why {name}",
    )


@pytest.fixture()
def store(tmp_path):
    store = SQLiteArticleStore(path=str(tmp_path / "articles.db"))
    store.open({})
    yield store
    store.close()


def test_returns_summary_and_reason_by_link(store) -> None:
    store.record_delivery([_article("acme"), _article("globex")])

    texts = store.kb_article_texts(["https://ex.com/acme", "https://ex.com/globex"])

    assert texts == {
        "https://ex.com/acme": ("Summary of acme", "Why acme"),
        "https://ex.com/globex": ("Summary of globex", "Why globex"),
    }


def test_the_latest_delivery_wins(store) -> None:
    store.record_delivery([_article("acme", "First")])
    store.record_delivery([_article("acme", "Second")])

    assert store.kb_article_texts(["https://ex.com/acme"]) == {
        "https://ex.com/acme": ("Second", "Why acme")
    }


def test_unknown_and_pruned_links_are_absent(store) -> None:
    """@AC-ask-6: after pruning only the citation record remains."""
    store.record_delivery([_article("old"), _article("new")])
    store._require_connection().execute(
        "UPDATE delivered_articles SET delivered_at = ? WHERE link = ?",
        (
            (datetime.now(timezone.utc) - timedelta(days=200)).isoformat(),
            "https://ex.com/old",
        ),
    )
    store.prune(datetime.now(timezone.utc) - timedelta(days=90))

    texts = store.kb_article_texts(
        ["https://ex.com/old", "https://ex.com/new", "https://ex.com/never"]
    )

    assert set(texts) == {"https://ex.com/new"}


def test_many_links_in_one_call(store) -> None:
    store.record_delivery([_article(f"a{i}") for i in range(1200)])

    links = [f"https://ex.com/a{i}" for i in range(1200)]

    assert len(store.kb_article_texts(links)) == 1200


def test_no_links_returns_nothing(store) -> None:
    assert store.kb_article_texts([]) == {}


def test_it_needs_no_table_beyond_version_2() -> None:
    """ADR-0024 added no table; later versions only add their own."""
    assert SCHEMA_VERSION >= 2


def test_a_third_party_store_returns_nothing_by_default() -> None:
    class Minimal(ArticleStore):
        def open(self, config):  # pragma: no cover - not called
            pass

        def has_delivered(self, link):  # pragma: no cover
            return False

        def record_delivery(self, articles):  # pragma: no cover
            pass

        def delivered_between(self, start, end):  # pragma: no cover
            return []

        def prune(self, older_than):  # pragma: no cover
            return 0

        def close(self):  # pragma: no cover
            pass

    assert Minimal().kb_article_texts(["https://ex.com/a"]) == {}

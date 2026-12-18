# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""``kb_scope``: daily runs keep, builds extract kept articles (TASK-098, ADR-0031).

@AC-kbinfo-1: relevant articles the digest left out are kept, unsummarised, and
the next build extracts them. @AC-kbinfo-2: by default only delivered articles
are extracted. Each run drives main() with a real SQLite store and stubbed
source, model and delivery.
"""

import json
import logging
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.config import _DEFAULT_CONFIG
from src.dailyscout.config_schema import validate
from src.dailyscout.kb.build import main as build
from src.dailyscout.llm.base import ArticleMentions, LLMAdapter, OrganisationMention
from src.dailyscout.models import NewsArticle
from src.dailyscout.store.base import ArticleStore, StoreError
from src.dailyscout.store.sqlite import SQLiteArticleStore


def _article(n: int, score: int) -> NewsArticle:
    return NewsArticle(
        title=f"Story {n}",
        link=f"https://ex.com/{n}",
        description=f"Snippet {n}",
        published="",
        source="Wire",
        region="EMEA",
        relevance_score=score,
        category="Tech",
    )


# Seven relevant articles, best first by score: 9, 8, 7, 6, 5, 5, 5.
ARTICLES = [_article(n, s) for n, s in enumerate([5, 9, 6, 8, 5, 7, 5], 1)]


class Harness:
    def __init__(self, tmp_path, **config) -> None:
        self.path = str(tmp_path / "s.db")
        self.config = {
            "store_path": self.path,
            "top_n_stories": 2,
            "collect_max_per_run": 3,
            **config,
        }

    def run(self, articles=ARTICLES, dry_run=False, store=None) -> int:
        self.llm = MagicMock()
        # Like the built-in adapters: a stable sort by score, then the cut.
        self.llm.filter_and_categorize.side_effect = lambda arts, cfg: sorted(
            arts, key=lambda a: -a.relevance_score
        )[: cfg["top_n_stories"]]
        self.llm.generate_summaries.side_effect = lambda arts, cfg: [
            setattr(a, "summary", f"Summary of {a.title}") or a for a in arts
        ]
        self.llm.usage.return_value = None
        self.delivery = MagicMock()
        self.delivery.deliver.return_value = True
        self.delivery.format_message.side_effect = lambda arts: [a.link for a in arts]
        self.source = MagicMock()
        self.source.fetch.return_value = [
            NewsArticle(**{**a.__dict__}) for a in articles
        ]
        with (
            patch("src.dailyscout.pipeline.load_config", return_value=dict(self.config)),
            patch("src.dailyscout.pipeline.create_source", return_value=self.source),
            patch("src.dailyscout.pipeline.create_llm", return_value=self.llm),
            patch("src.dailyscout.pipeline.create_delivery", return_value=self.delivery),
            patch(
                "src.dailyscout.pipeline.create_store",
                return_value=store or SQLiteArticleStore(path=self.path),
            ),
        ):
            from src.dailyscout.pipeline import main

            return main(dry_run=dry_run)

    def rows(self, query: str) -> list[tuple]:
        store = SQLiteArticleStore(path=self.path)
        store.open({})
        found = [tuple(r) for r in store._require_connection().execute(query)]
        store.close()
        return found

    @property
    def digest(self) -> list[str]:
        return self.delivery.deliver.call_args.args[0]


class TestSetting:
    def test_the_default_is_delivered(self) -> None:
        assert _DEFAULT_CONFIG["kb_scope"] == "delivered"

    @pytest.mark.parametrize("value", ["delivered", "kept"])
    def test_both_values_are_accepted(self, value) -> None:
        assert validate({"kb_scope": value}) == []

    @pytest.mark.parametrize("value", ["all", "", 1, True])
    def test_anything_else_is_refused(self, value) -> None:
        assert any("kb_scope" in e for e in validate({"kb_scope": value}))


class TestDailyRun:
    def test_the_digest_is_the_same_and_the_rest_is_kept(self, tmp_path) -> None:
        """@AC-kbinfo-1."""
        delivered = Harness(tmp_path / "a")
        delivered.run()
        kept = Harness(tmp_path / "b", kb_scope="kept")

        assert kept.run() == 0

        assert kept.digest == delivered.digest == ["https://ex.com/2", "https://ex.com/4"]
        assert kept.rows(
            "SELECT link, kept_only, summary FROM collected_articles ORDER BY id"
        ) == [
            ("https://ex.com/6", 1, None),
            ("https://ex.com/3", 1, None),
            ("https://ex.com/1", 1, None),
        ]
        summarised = kept.llm.generate_summaries.call_args.args[0]
        assert [a.link for a in summarised] == ["https://ex.com/2", "https://ex.com/4"]

    def test_by_default_nothing_is_kept(self, tmp_path) -> None:
        """@AC-kbinfo-2."""
        h = Harness(tmp_path)
        assert h.run() == 0
        assert h.rows("SELECT COUNT(*) FROM collected_articles") == [(0,)]
        assert h.llm.filter_and_categorize.call_args.args[1]["top_n_stories"] == 2

    def test_a_dry_run_says_how_many_would_be_kept_and_records_nothing(
        self, tmp_path, capsys
    ) -> None:
        h = Harness(tmp_path, kb_scope="kept")
        assert h.run(dry_run=True) == 0
        assert "3 more would be kept for the knowledge base" in capsys.readouterr().out
        assert h.rows("SELECT COUNT(*) FROM collected_articles") == [(0,)]

    def test_a_store_that_cannot_keep_is_refused_before_fetching(
        self, tmp_path, caplog
    ) -> None:
        store = MagicMock(spec=ArticleStore)
        type(store).record_kept = ArticleStore.record_kept
        h = Harness(tmp_path, kb_scope="kept")

        with caplog.at_level(logging.ERROR):
            assert h.run(store=store) == 1

        assert "cannot keep articles for the knowledge base" in caplog.text
        h.source.fetch.assert_not_called()

    def test_failing_to_keep_does_not_fail_the_delivered_run(self, tmp_path, caplog) -> None:
        h = Harness(tmp_path, kb_scope="kept")
        with (
            patch.object(
                SQLiteArticleStore, "record_kept", side_effect=StoreError("disk full")
            ),
            caplog.at_level(logging.WARNING),
        ):
            assert h.run() == 0
        assert "disk full" in caplog.text
        assert h.rows("SELECT COUNT(DISTINCT link) FROM delivered_articles") == [(2,)]


class _FakeLLM(LLMAdapter):
    def __init__(self) -> None:
        self.sent: list[str] = []

    def filter_and_categorize(self, articles, config):
        return articles

    def generate_summaries(self, articles, config):
        return articles

    def extract_mentions(self, articles, config):
        self.sent += [a.link for a in articles]
        return [
            ArticleMentions(a, [OrganisationMention("Acme", "Acme acts.")]) for a in articles
        ]


def _build(h: Harness, tmp_path) -> _FakeLLM:
    config = tmp_path / "config.json"
    config.write_text(
        json.dumps({**h.config, "kb_path": str(tmp_path / "kb"), "batch_sleep_seconds": 0})
    )
    llm = _FakeLLM()
    with patch("src.dailyscout.kb.build.create_llm", return_value=llm):
        assert build(str(config)) == 0
    return llm


class TestBuild:
    def test_kept_articles_are_extracted_with_the_delivered_ones(self, tmp_path) -> None:
        """@AC-kbinfo-1."""
        h = Harness(tmp_path, kb_scope="kept")
        h.run()

        llm = _build(h, tmp_path)

        assert sorted(llm.sent) == sorted(f"https://ex.com/{n}" for n in (1, 2, 3, 4, 6))
        cited = dict(h.rows("SELECT link, delivered FROM kb_citations"))
        assert cited["https://ex.com/2"] == 1 and cited["https://ex.com/6"] == 0

    def test_by_default_only_delivered_articles_are_extracted(self, tmp_path) -> None:
        """@AC-kbinfo-2: kept articles stay out unless the reader opts in."""
        h = Harness(tmp_path, kb_scope="kept")
        h.run()
        h.config["kb_scope"] = "delivered"

        llm = _build(h, tmp_path)

        assert sorted(llm.sent) == ["https://ex.com/2", "https://ex.com/4"]

    def test_a_kept_article_delivered_later_is_cited_as_delivered(self, tmp_path) -> None:
        h = Harness(tmp_path, kb_scope="kept")
        h.run()
        _build(h, tmp_path)
        # The next run finds only the kept article 6, and delivers it.
        h.run(articles=[_article(6, 7)])

        _build(h, tmp_path)

        assert dict(h.rows("SELECT link, delivered FROM kb_citations"))["https://ex.com/6"] == 1

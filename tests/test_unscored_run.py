# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""A run whose model scored nothing says so, not that the day was quiet (#616)."""

import logging
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.models import NewsArticle
from src.dailyscout.store.sqlite import SQLiteArticleStore

QUIET = "No relevant articles after filtering"
FAILED = "The model scored none of the 2 new article(s)"


def _run(tmp_path, scored: int, **config) -> int:
    """A run over two new articles, of which the model scored *scored*, all low."""
    articles = [
        NewsArticle(f"Story {n}", f"https://e.com/{n}", "", "", "Wire", "")
        for n in range(2)
    ]

    def score(found, _config):
        for article in found[:scored]:
            article.relevance_score, article.category = 1, "Skip"
        return []

    llm = MagicMock()
    llm.filter_and_categorize.side_effect = score
    llm.generate_summaries.side_effect = lambda found, _config: found
    llm.usage.return_value = None
    source = MagicMock()
    source.fetch.return_value = articles
    store = SQLiteArticleStore(path=str(tmp_path / "s.db"))
    with (
        patch("src.dailyscout.pipeline.load_config", return_value=config),
        patch("src.dailyscout.pipeline.create_source", return_value=source),
        patch("src.dailyscout.pipeline.create_llm", return_value=llm),
        patch("src.dailyscout.pipeline.create_delivery"),
        patch("src.dailyscout.pipeline.create_store", return_value=store),
    ):
        from src.dailyscout.pipeline import main

        return main()


def test_a_model_that_answers_nothing_is_an_error(tmp_path, caplog):
    with caplog.at_level(logging.WARNING):
        assert _run(tmp_path, scored=0) == 1
    (record,) = [r for r in caplog.records if FAILED in r.message]
    assert record.levelno == logging.ERROR
    assert QUIET not in caplog.text


@pytest.mark.parametrize("scored", [1, 2])
def test_a_quiet_day_is_still_a_quiet_day(tmp_path, caplog, scored):
    with caplog.at_level(logging.WARNING):
        assert _run(tmp_path, scored=scored) == 1
    assert QUIET in caplog.text
    assert "scored none" not in caplog.text


def test_a_run_with_stakes_says_so_too(tmp_path, caplog):
    """Nothing was marked either, so there is no impact to deliver."""
    stakes = [{"name": "Clinic app", "about": "Telemedicine"}]
    with caplog.at_level(logging.WARNING):
        assert _run(tmp_path, scored=0, stakes=stakes) == 1
    assert FAILED in caplog.text
    assert QUIET not in caplog.text


def test_a_collecting_run_says_so_too(tmp_path, caplog):
    with caplog.at_level(logging.WARNING):
        _run(tmp_path, scored=0, delivery_schedule="weekly")
    assert FAILED in caplog.text

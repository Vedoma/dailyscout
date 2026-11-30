# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Extraction for the knowledge base (TASK-040, ADR-0023 What the model is asked)."""

import pytest

from src.dailyscout.llm.base import LLMAdapter
from src.dailyscout.models import NewsArticle

PROFILE = {"profile": {"interests": ["payments", "AI regulation"]}}


def _article(n: int, **kwargs) -> NewsArticle:
    fields = dict(
        title=f"Story {n}",
        link=f"https://ex.com/{n}",
        description="teaser",
        published="2026-10-01",
        source="Wire",
        region="EMEA",
        summary=f"Summary {n}",
        reasoning=f"Reason {n}",
    )
    fields.update(kwargs)
    return NewsArticle(**fields)


def _org(name="Acme", statement="Acme raised prices."):
    return {"name": name, "statement": statement}


# ---------------------------------------------------------------------------
# The interface and the four built-in adapters
# ---------------------------------------------------------------------------


class _OldAdapter(LLMAdapter):
    def filter_and_categorize(self, articles, config):
        return articles

    def generate_summaries(self, articles, config):
        return articles


def test_an_adapter_without_extraction_still_works_and_says_so() -> None:
    with pytest.raises(NotImplementedError, match="_OldAdapter does not support"):
        _OldAdapter().extract_mentions([_article(1)], {})

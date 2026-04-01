# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for src/dailyscout/models.py."""

from src.dailyscout.models import NewsArticle


def test_newsarticle_required_fields():
    article = NewsArticle(
        title="Test",
        link="https://example.com",
        description="A test article",
        published="2024-01-01",
        source="TestFeed",
        region="EMEA",
    )
    assert article.title == "Test"
    assert article.link == "https://example.com"
    assert article.description == "A test article"
    assert article.published == "2024-01-01"
    assert article.source == "TestFeed"
    assert article.region == "EMEA"


def test_newsarticle_defaults():
    article = NewsArticle(
        title="T",
        link="http://x.com",
        description="d",
        published="unknown",
        source="S",
        region="R",
    )
    assert article.relevance_score == 0
    assert article.category is None
    assert article.reasoning is None
    assert article.summary is None


def test_newsarticle_mutable_fields():
    article = NewsArticle(
        title="T",
        link="http://x.com",
        description="d",
        published="unknown",
        source="S",
        region="R",
    )
    article.relevance_score = 8
    article.category = "Tech"
    article.summary = "A summary."
    assert article.relevance_score == 8
    assert article.category == "Tech"
    assert article.summary == "A summary."


def test_newsarticle_equality():
    kwargs = dict(
        title="T",
        link="http://x.com",
        description="d",
        published="unknown",
        source="S",
        region="R",
    )
    assert NewsArticle(**kwargs) == NewsArticle(**kwargs)

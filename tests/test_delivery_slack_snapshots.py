# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Snapshot tests for Slack Block Kit output."""

import pytest

from src.dailyscout.delivery.slack import SlackAdapter
from tests.conftest import make_article


@pytest.fixture()
def adapter() -> SlackAdapter:
    return SlackAdapter(webhook_url="https://hooks.slack.com/test")


class TestSlackSnapshots:
    def test_single_tech_article(self, adapter, snapshot, frozen_now):
        articles = [make_article(title="AI Breakthrough", relevance_score=9)]
        assert adapter.format_message(articles) == snapshot

    def test_single_business_article(self, adapter, snapshot, frozen_now):
        articles = [
            make_article(
                title="Market Update",
                category="Business",
                relevance_score=7,
                summary="Markets showed mixed results today.",
            )
        ]
        assert adapter.format_message(articles) == snapshot

    def test_mixed_categories(self, adapter, snapshot, frozen_now):
        articles = [
            make_article(title="Tech Story", category="Tech", relevance_score=9),
            make_article(
                title="Business Story",
                category="Business",
                relevance_score=7,
                summary="A business story summary.",
            ),
        ]
        assert adapter.format_message(articles) == snapshot

    def test_empty_articles(self, adapter, snapshot, frozen_now):
        assert adapter.format_message([]) == snapshot

    def test_multiple_regions(self, adapter, snapshot, frozen_now):
        articles = [
            make_article(title="US Story", region="US/NORAM", relevance_score=9),
            make_article(title="EMEA Story", region="EMEA", relevance_score=8),
            make_article(title="APAC Story", region="APAC", relevance_score=7),
        ]
        assert adapter.format_message(articles) == snapshot

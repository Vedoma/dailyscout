# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Topics, places and areas in extraction (TASK-099, ADR-0031).

@AC-kbinfo-4: topics and places are kept, each with what the article says.
@AC-kbinfo-5: code, not the model, puts a place in its area. @AC-kbinfo-6: a
malformed topic or place is ignored and the rest of the answer counts.
"""

import logging
from unittest.mock import patch

import pytest

from src.dailyscout.kb import areas
from src.dailyscout.kb.areas import AREAS, area_of, areas_of
from src.dailyscout.kb.build import main
from src.dailyscout.llm._extract import (
    MAX_PER_ARTICLE,
    MAX_SHORT_NAME,
    apply_mentions,
    build_extract_system,
    format_articles_for_extraction,
    tool_parameters,
)
from src.dailyscout.llm.base import ArticleMentions, LLMAdapter, Mention
from src.dailyscout.models import NewsArticle
from src.dailyscout.store.sqlite import SQLiteArticleStore


def _article(n: int, **kwargs) -> NewsArticle:
    fields = dict(
        title=f"Story {n}",
        link=f"https://ex.com/{n}",
        description=f"Snippet {n}",
        published="",
        source="Wire",
        region="EMEA",
        summary=f"Summary {n}",
        reasoning=f"Reason {n}",
    )
    fields.update(kwargs)
    return NewsArticle(**fields)


def _named(name: str, statement: str = "It says so.") -> dict:
    return {"name": name, "statement": statement}


def _entry(**kwargs) -> dict:
    return {"article_number": 1, "organisations": [], "themes": [], **kwargs}


class TestWhatTheModelIsAsked:
    def test_the_tool_asks_for_topics_and_places_with_statements(self) -> None:
        item = tool_parameters({})["properties"]["results"]["items"]
        for key in ("topics", "places"):
            assert key in item["required"]
            assert item["properties"][key]["maxItems"] == MAX_PER_ARTICLE
            assert item["properties"][key]["items"]["required"] == ["name", "statement"]

    def test_the_prompt_asks_for_english_topics_and_country_names(self) -> None:
        system = build_extract_system({})
        assert "topics the article is about" in system
        assert "'European Union'" in system and "'Worldwide'" in system
        assert "in English" in system

    def test_an_article_without_a_summary_shows_its_snippet(self) -> None:
        prompt = format_articles_for_extraction([_article(1, summary=None)])
        assert "<snippet>Snippet 1</snippet>" in prompt
        assert "<summary>" not in prompt

    def test_an_article_with_a_summary_shows_it_and_not_the_snippet(self) -> None:
        prompt = format_articles_for_extraction([_article(1)])
        assert "<summary>Summary 1</summary>" in prompt
        assert "Snippet" not in prompt


class TestValidation:
    def test_topics_and_places_are_kept_with_their_statements(self) -> None:
        """@AC-kbinfo-4."""
        found = apply_mentions(
            [_article(1)],
            [
                _entry(
                    topics=[_named("canine diagnostics", "A new test for dogs.")],
                    places=[_named("Germany", "Approved there.")],
                )
            ],
            [],
        )
        assert found[0].topics == [Mention("canine diagnostics", "A new test for dogs.")]
        assert found[0].places == [Mention("Germany", "Approved there.")]

    def test_a_malformed_topic_is_ignored_and_the_rest_counts(self, caplog) -> None:
        """@AC-kbinfo-6."""
        with caplog.at_level(logging.WARNING):
            found = apply_mentions(
                [_article(1)],
                [
                    _entry(
                        organisations=[_named("Acme")],
                        topics=[_named("x" * 300), _named("telemedicine"), {"name": 3}],
                        places=[_named("France")],
                    )
                ],
                [],
            )
        assert [t.name for t in found[0].topics] == ["telemedicine"]
        assert [p.name for p in found[0].places] == ["France"]
        assert [o.name for o in found[0].organisations] == ["Acme"]
        assert "topic name or statement missing or too long" in caplog.text

    def test_the_name_limit_is_inclusive(self) -> None:
        found = apply_mentions(
            [_article(1)], [_entry(topics=[_named("t" * MAX_SHORT_NAME)])], []
        )
        assert len(found[0].topics) == 1

    def test_at_most_five_and_once_per_name_ignoring_case(self, caplog) -> None:
        names = ["a", "A", "b", "c", "d", "e", "f"]
        found = apply_mentions(
            [_article(1)], [_entry(places=[_named(n) for n in names])], []
        )
        assert [p.name for p in found[0].places] == ["a", "b", "c", "d", "e"]

    @pytest.mark.parametrize("raw", ["Germany", {"name": "x"}, 7])
    def test_a_list_that_is_not_a_list_is_ignored(self, raw) -> None:
        found = apply_mentions([_article(1)], [_entry(places=raw, topics=raw)], [])
        assert found[0].places == [] and found[0].topics == []

    def test_an_answer_without_topics_or_places_still_counts(self) -> None:
        found = apply_mentions(
            [_article(1)], [_entry(organisations=[_named("Acme")])], []
        )
        assert [o.name for o in found[0].organisations] == ["Acme"]
        assert found[0].topics == [] and found[0].places == []


class TestAreas:
    """@AC-kbinfo-5."""

    @pytest.mark.parametrize(
        ("place", "area"),
        [
            ("Germany", "Europe"),
            ("european union", "Europe"),
            ("  United   Kingdom ", "Europe"),
            ("USA", "North America"),
            ("Brazil", "Latin America and the Caribbean"),
            ("South Korea", "Asia-Pacific"),
            ("United Arab Emirates", "Middle East and North Africa"),
            ("Kenya", "Sub-Saharan Africa"),
            ("Worldwide", "Worldwide"),
        ],
    )
    def test_a_known_place_has_its_area(self, place, area) -> None:
        assert area_of(place) == area

    def test_an_unknown_place_has_no_area(self) -> None:
        assert area_of("Atlantis") is None

    def test_every_area_is_one_of_the_seven(self) -> None:
        assert len(AREAS) == 7
        assert set(areas._AREA_OF.values()) == set(AREAS)

    def test_no_place_is_in_two_areas(self) -> None:
        seen: dict[str, str] = {}
        for area, names in areas._PLACES.items():
            for name in names:
                key = name.casefold()
                assert seen.setdefault(key, area) == area, name

    def test_areas_of_lists_each_area_once_in_order(self) -> None:
        assert areas_of(["Japan", "France", "Atlantis", "Germany"]) == [
            "Europe",
            "Asia-Pacific",
        ]


class _TopicalLLM(LLMAdapter):
    def filter_and_categorize(self, articles, config):
        return articles

    def generate_summaries(self, articles, config):
        return articles

    def extract_mentions(self, articles, config):
        return [
            ArticleMentions(
                a,
                topics=[Mention("telemedicine", "Remote consultations grow.")],
                places=[Mention("Japan", "A pilot runs there.")],
            )
            for a in articles
        ]


def test_a_build_stores_topics_and_places(tmp_path) -> None:
    """@AC-kbinfo-4: what the model returns is stored, kind by kind."""
    path = tmp_path / "articles.db"
    config = tmp_path / "config.json"
    config.write_text(
        '{"store_path": "%s", "kb_path": "%s", "batch_sleep_seconds": 0}'
        % (path, tmp_path / "kb")
    )
    store = SQLiteArticleStore(path=str(path))
    store.open({})
    store.record_delivery([_article(1)])
    store.close()

    with patch("src.dailyscout.kb.build.create_llm", return_value=_TopicalLLM()):
        assert main(str(config)) == 0

    store = SQLiteArticleStore(path=str(path))
    store.open({})
    mentions = sorted((m.kind, m.name, m.statement) for m in store.kb_snapshot().mentions)
    store.close()
    assert mentions == [
        ("place", "Japan", "A pilot runs there."),
        ("topic", "telemedicine", "Remote consultations grow."),
    ]

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Sections and suggestions (TASK-104, ADR-0032 4. The answer; 5. What is shown; 7).

@AC-research-6: suggestions are shown apart, labelled, each with its evidence;
one citing nothing is not shown. @AC-research-9: a connected agent gets the same.
"""

import json
import logging
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.kb import ask as asking
from src.dailyscout.kb.select import KBDocument
from src.dailyscout.llm._answer import (
    CONTEXT_KEY,
    MAX_SECTIONS,
    MAX_SUGGESTIONS,
    apply_answer,
    build_answer_system,
    format_prompt,
)
from src.dailyscout.llm.base import (
    AnswerSection,
    AnswerSentence,
    KBAnswer,
    LLMAdapter,
    QuestionPlan,
)
from src.dailyscout.models import NewsArticle
from src.dailyscout.store.base import KBCitation
from src.dailyscout.store.sqlite import SQLiteArticleStore

ARTICLES = [
    NewsArticle(
        title=f"T{n}",
        link=f"https://ex.com/{n}",
        description="",
        published="",
        source="Wire",
        region="",
    )
    for n in (1, 2, 3)
]


def _s(text: str, *articles) -> dict:
    return {"text": text, "articles": list(articles)}


class TestValidation:
    def test_sections_and_suggestions_are_kept_with_their_citations(self) -> None:
        answer = apply_answer(
            ARTICLES,
            {
                "answerable": True,
                "sections": [
                    {"heading": "Europe", "sentences": [_s("EU rules tighten.", 1)]},
                    {
                        "heading": "Asia-Pacific",
                        "sentences": [_s("Japan pilots grow.", 2, 3)],
                    },
                ],
                "suggestions": [_s("Pilot triage under the AI Act.", 1, 2)],
            },
        )
        assert answer.sections == [
            AnswerSection("Europe", (AnswerSentence("EU rules tighten.", (1,)),)),
            AnswerSection(
                "Asia-Pacific", (AnswerSentence("Japan pilots grow.", (2, 3)),)
            ),
        ]
        assert [s.text for s in answer.sentences] == [
            "EU rules tighten.",
            "Japan pilots grow.",
        ]
        assert answer.suggestions == [
            AnswerSentence("Pilot triage under the AI Act.", (1, 2))
        ]
        assert answer.cited() == [1, 2, 3]

    def test_a_suggestion_citing_nothing_it_was_given_is_dropped(self, caplog) -> None:
        """@AC-research-6."""
        with caplog.at_level(logging.WARNING):
            answer = apply_answer(
                ARTICLES,
                {
                    "answerable": True,
                    "sections": [{"heading": "H", "sentences": [_s("Fact.", 1)]}],
                    "suggestions": [_s("Unsupported.", 99), _s("Also unsupported.")],
                },
            )
        assert answer.suggestions == []
        assert "suggestion cites no article it was given" in caplog.text

    def test_a_bad_heading_drops_the_heading_not_the_section(self) -> None:
        answer = apply_answer(
            ARTICLES,
            {
                "answerable": True,
                "sections": [{"heading": "x" * 81, "sentences": [_s("F.", 1)]}],
            },
        )
        assert answer.sections == [AnswerSection(None, (AnswerSentence("F.", (1,)),))]

    def test_a_section_left_with_no_sentence_is_dropped(self) -> None:
        answer = apply_answer(
            ARTICLES,
            {
                "answerable": True,
                "sections": [{"heading": "Empty", "sentences": [_s("No.")]}],
            },
        )
        assert answer.sections == [] and not answer.answered

    def test_limits_on_sections_and_suggestions(self) -> None:
        answer = apply_answer(
            ARTICLES,
            {
                "answerable": True,
                "sections": [
                    {"heading": f"H{i}", "sentences": [_s(f"S{i}.", 1)]}
                    for i in range(9)
                ],
                "suggestions": [_s(f"G{i}.", 1) for i in range(9)],
            },
        )
        assert len(answer.sections) == MAX_SECTIONS
        assert len(answer.suggestions) == MAX_SUGGESTIONS

    def test_an_adapter_returning_sentences_alone_shows_one_section(self) -> None:
        answer = KBAnswer(ARTICLES, True, [AnswerSentence("Only.", (1,))])
        assert answer.parts() == [AnswerSection(None, (AnswerSentence("Only.", (1,)),))]


class TestPrompt:
    def test_no_suggestions_unless_the_question_asks(self) -> None:
        assert "Give no suggestions" in build_answer_system({})

    def test_suggestions_name_the_focus_area_and_are_not_advice(self) -> None:
        system = build_answer_system(
            {CONTEXT_KEY: {"suggestions": True, "focus_area": "Europe"}}
        )
        assert "in Europe, where the reader wants to apply them" in system
        assert "never present it as legal, medical or veterinary advice" in system

    def test_the_figures_are_an_escaped_element(self) -> None:
        prompt = format_prompt(
            "q", ARTICLES, {CONTEXT_KEY: {"figures": "Based on <3>."}}
        )
        assert prompt.endswith("<figures>Based on &lt;3&gt;.</figures>")

    def test_an_article_carries_topics_places_areas_and_a_date(self) -> None:
        document = KBDocument(
            KBCitation(
                "https://ex.com/1", "T", "Wire", "", "2026-12-10T08:00:00+00:00"
            ),
            statements=[("Acme", "Acme acts.")],
            topics=[("telemedicine", "It grows.")],
            places=[("Japan", "A pilot.")],
        )
        article = document.to_article()
        assert article.description == (
            "Acme: Acme acts.\nTopic telemedicine: It grows.\nPlace Japan: A pilot."
        )
        assert article.region == "Asia-Pacific"
        assert article.published == "2026-12-10"


class Writer(LLMAdapter):
    def __init__(self, plan=None) -> None:
        self.plan = plan or QuestionPlan(
            terms=["telemedicine"],
            areas=["Europe"],
            focus_area="Europe",
            wants_suggestions=True,
        )
        self.context: dict = {}

    def filter_and_categorize(self, articles, config):  # pragma: no cover
        return articles

    def generate_summaries(self, articles, config):  # pragma: no cover
        return articles

    def plan_question(self, question, config):
        return self.plan

    def answer_question(self, question, articles, config):
        self.context = config[CONTEXT_KEY]
        return apply_answer(
            articles,
            {
                "answerable": True,
                "sections": [
                    {
                        "heading": "Europe",
                        "sentences": [_s("Clinics adopt <b>it</b>.", 1)],
                    },
                    {
                        "heading": "Asia-Pacific",
                        "sentences": [_s("Japan pilots it.", 2)],
                    },
                ],
                "suggestions": [
                    _s("Start with [a pilot](javascript:x).", 1, 2),
                    _s("Bad.", 9),
                ],
            },
        )


@pytest.fixture()
def config_path(tmp_path) -> str:
    path = str(tmp_path / "s.db")
    store = SQLiteArticleStore(path=path)
    store.open({})
    connection = store._require_connection()
    with connection:
        connection.execute("INSERT INTO kb_builds (finished_at) VALUES ('t')")
        for n, place, delivered in [(1, "Germany", 1), (2, "Japan", 0)]:
            connection.execute(
                "INSERT INTO kb_citations VALUES (?, ?, 'Wire', '', ?, '', ?)",
                (
                    f"https://ex.com/{n}",
                    f"Story {n}",
                    f"2026-12-1{n}T08:00:00+00:00",
                    delivered,
                ),
            )
            connection.executemany(
                "INSERT INTO kb_mentions VALUES (?, ?, ?, ?, 1)",
                [
                    (f"https://ex.com/{n}", "topic", "telemedicine", "Grows."),
                    (f"https://ex.com/{n}", "place", place, "There."),
                ],
            )
    store.close()
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"store_path": path}))
    return str(config)


def _invoke(config_path, *extra, llm=None):
    llm = llm or Writer()
    with patch.object(asking, "create_llm", return_value=llm):
        result = CliRunner().invoke(
            cli,
            [
                "kb",
                "ask",
                "What can I apply in Europe?",
                "--config",
                config_path,
                *extra,
            ],
        )
    return result, llm


class TestShown:
    def test_sections_suggestions_figures_and_sources(self, config_path) -> None:
        """@AC-research-6."""
        result, llm = _invoke(config_path)
        out = result.output
        assert result.exit_code == 0, out
        assert out.index("Europe\nClinics adopt <b>it</b>. [1]") < out.index(
            "Asia-Pacific\n"
        )
        assert (
            "Suggestions (Daily Scout's inference from the cited articles, not statements "
            "made by them):\n- Start with [a pilot](javascript:x). [1, 2]"
        ) in out
        assert "Bad." not in out
        assert (
            "Based on 2 articles read 2026-12-11 to 2026-12-12: Europe 1, Asia-Pacific 1."
            in out
        )
        # Equal matches rank newest first, so Story 2 is source 1.
        assert "[1] Story 2 — Wire, read 2026-12-12 (Asia-Pacific)" in out
        assert "[2] Story 1 — Wire, delivered 2026-12-11 (Europe)" in out
        assert (
            llm.context["suggestions"] is True and llm.context["focus_area"] == "Europe"
        )
        assert llm.context["figures"].startswith("Based on 2 articles")

    def test_markdown_is_escaped_and_links_only_web_links(self, config_path) -> None:
        result, _ = _invoke(config_path, "--format", "markdown")
        out = result.output
        assert result.exit_code == 0, out
        assert out.startswith("# What can I apply in Europe?\n")
        assert "## Europe\n\n- Clinics adopt &lt;b&gt;it&lt;/b&gt;. [1]" in out
        assert "## Suggestions" in out and "\\[a pilot\\](javascript:x)" in out
        assert (
            "2. [Story 1](https://ex.com/1), Wire, delivered 2026-12-11 (Europe)" in out
        )

    def test_a_question_that_asks_nothing_gets_no_suggestions_prompt(
        self, config_path
    ) -> None:
        llm = Writer(QuestionPlan(terms=["telemedicine"]))
        _invoke(config_path, llm=llm)
        assert llm.context["suggestions"] is False


mcp_client = pytest.importorskip("mcp.client")


def test_the_mcp_ask_tool_returns_sections_suggestions_and_figures(config_path) -> None:
    """@AC-research-9."""
    import anyio

    from src.dailyscout.kb import serve

    config = json.loads(open(config_path).read())

    async def run():
        async with mcp_client.Client(serve.build_server(config)) as client:
            return await client.call_tool(
                "ask", {"question": "What can I apply in Europe?"}
            )

    with patch.object(asking, "create_llm", return_value=Writer()):
        data = anyio.run(run).structured_content

    assert [s["heading"] for s in data["sections"]] == ["Europe", "Asia-Pacific"]
    assert data["suggestions"] == [
        {"text": "Start with [a pilot](javascript:x).", "sources": [1, 2]}
    ]
    assert data["figures"]["by_area"] == [
        {"area": "Europe", "articles": 1},
        {"area": "Asia-Pacific", "articles": 1},
    ]
    assert [s["was_delivered"] for s in data["sources"]] == [False, True]
    assert len(data["sentences"]) == 2

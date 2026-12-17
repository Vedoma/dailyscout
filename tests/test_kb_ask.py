# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""``dailyscout kb ask`` (TASK-049, ADR-0024 What is shown, The CLI command).

Derived from docs/spec/behavior/knowledge-base-asking.feature; each test names
the @AC-ask id it covers. A real store and a real build; the model is a fake.
"""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.kb.ask import plain
from src.dailyscout.kb.build import main as build_main
from src.dailyscout.llm.base import (
    AnswerSentence,
    ArticleMentions,
    KBAnswer,
    LLMAdapter,
    OrganisationMention,
)
from src.dailyscout.models import NewsArticle
from src.dailyscout.store.sqlite import SQLiteArticleStore

ORGS = {1: "Acme", 2: "Acme", 3: "Globex", 4: "Initech"}


class FakeLLM(LLMAdapter):
    """Extracts one organisation per article; answers by citing what it is told."""

    def __init__(self, cite=(1,), answerable=True, fail=False) -> None:
        self.questions: list[tuple[str, list[NewsArticle]]] = []
        self.cite = cite
        self.answerable = answerable
        self.fail = fail

    def filter_and_categorize(self, articles, config):  # pragma: no cover
        return articles

    def generate_summaries(self, articles, config):  # pragma: no cover
        return articles

    def extract_mentions(self, articles, config):
        return [
            ArticleMentions(
                a,
                [
                    OrganisationMention(
                        ORGS[int(a.link.rsplit("/", 1)[1])], f"It did {a.title}."
                    )
                ],
            )
            for a in articles
        ]

    def answer_question(self, question, articles, config):
        self.questions.append((question, articles))
        self._record_usage("fake-writer", 300, 40)
        if self.fail:
            raise TimeoutError("provider timed out")
        sentences = [
            AnswerSentence(f"Sentence citing {n}.", (n,))
            for n in self.cite
            if n <= len(articles)
        ]
        return KBAnswer(articles, self.answerable, sentences)


class NoAnswering(LLMAdapter):
    def filter_and_categorize(self, articles, config):  # pragma: no cover
        return articles

    def generate_summaries(self, articles, config):  # pragma: no cover
        return articles


def _article(n: int, **overrides) -> NewsArticle:
    fields = {
        "title": f"Story {n}",
        "link": f"https://ex.com/{n}",
        "description": "",
        "published": "",
        "source": "Wire",
        "region": "",
        "summary": f"Summary {n}",
        "reasoning": f"Reason {n}",
    }
    fields.update(overrides)
    return NewsArticle(**fields)


class Setup:
    def __init__(self, tmp_path: Path, **overrides) -> None:
        self.store_path = tmp_path / "articles.db"
        self.config_path = tmp_path / "config.json"
        self.config = {
            "store_path": str(self.store_path),
            "batch_sleep_seconds": 0,
            **overrides,
        }
        self.config_path.write_text(json.dumps(self.config))

    def store(self) -> SQLiteArticleStore:
        store = SQLiteArticleStore(path=str(self.store_path))
        store.open({})
        return store

    def deliver(self, *articles: NewsArticle) -> None:
        store = self.store()
        store.record_delivery(list(articles))
        store.close()

    def build(self) -> None:
        with patch("src.dailyscout.kb.build.create_llm", return_value=FakeLLM()):
            assert build_main(str(self.config_path)) == 0

    def ask(self, question: str, llm: LLMAdapter | None = None):
        with patch("src.dailyscout.kb.ask.create_llm", return_value=llm or FakeLLM()):
            return CliRunner().invoke(
                cli, ["kb", "ask", question, "--config", str(self.config_path)]
            )


@pytest.fixture()
def built(tmp_path) -> Setup:
    setup = Setup(tmp_path)
    setup.deliver(*(_article(n) for n in (1, 2, 3, 4)))
    setup.build()
    return setup


class TestAnswered:
    def test_a_named_organisation_is_answered_from_its_articles(self, built) -> None:
        """@AC-ask-1."""
        llm = FakeLLM(cite=(1, 2))

        result = built.ask("What has Acme done?", llm)

        assert result.exit_code == 0, result.output
        question, given = llm.questions[0]
        assert question == "What has Acme done?"
        assert {a.link for a in given[:2]} == {"https://ex.com/1", "https://ex.com/2"}
        assert "Sentence citing 1. [1]" in result.output
        assert "Sentence citing 2. [2]" in result.output
        assert "Sources:" in result.output
        assert "[1] Story " in result.output and "Wire, delivered " in result.output
        assert "    https://ex.com/" in result.output

    def test_the_model_gets_summary_reason_and_statements(self, built) -> None:
        llm = FakeLLM()

        built.ask("Globex", llm)

        article = llm.questions[0][1][0]
        assert article.link == "https://ex.com/3"
        assert (article.summary, article.reasoning) == ("Summary 3", "Reason 3")
        assert article.description == "Globex: It did Story 3."

    def test_only_cited_articles_are_listed_renumbered_from_one(self, built) -> None:
        llm = FakeLLM(cite=(2,))

        result = built.ask("Acme", llm)

        assert "Sentence citing 2. [1]" in result.output
        assert "[2]" not in result.output

    def test_usage_is_reported_and_one_call_bounded(self, tmp_path, caplog) -> None:
        """@AC-ask-5."""
        setup = Setup(tmp_path, kb_ask_max_articles=2)
        setup.deliver(*(_article(n) for n in (1, 2, 3, 4)))
        setup.build()
        llm = FakeLLM()
        caplog.set_level("INFO")

        setup.ask("Story", llm)

        assert len(llm.questions) == 1
        assert len(llm.questions[0][1]) == 2
        assert "LLM usage: fake-writer — 1 call(s), 300 input / 40 output tokens" in caplog.text

    def test_a_pruned_article_is_cited_by_its_record(self, built) -> None:
        """@AC-ask-6."""
        store = built.store()
        store._require_connection().execute(
            "UPDATE delivered_articles SET delivered_at = ? WHERE link = ?",
            (
                (datetime.now(timezone.utc) - timedelta(days=400)).isoformat(),
                "https://ex.com/3",
            ),
        )
        store.prune(datetime.now(timezone.utc) - timedelta(days=90))
        store.close()
        llm = FakeLLM()

        result = built.ask("Globex", llm)

        article = llm.questions[0][1][0]
        assert article.link == "https://ex.com/3" and article.summary == ""
        assert "[1] Story 3 — Wire" in result.output
        assert "https://ex.com/3" in result.output


class TestNotAnswered:
    def test_nothing_matching_calls_no_model(self, built) -> None:
        """@AC-ask-3, with question planning off (ADR-0032, @AC-research-10)."""
        config = json.loads(built.config_path.read_text())
        built.config_path.write_text(json.dumps({**config, "kb_ask_plan": False}))
        with patch("src.dailyscout.kb.ask.create_llm") as create_llm:
            result = CliRunner().invoke(
                cli, ["kb", "ask", "quantum annealing", "--config", str(built.config_path)]
            )

        assert result.exit_code == 0
        assert "holds nothing about this question" in result.output
        create_llm.assert_not_called()

    def test_the_model_finding_no_answer_is_said_plainly(self, built) -> None:
        """@AC-ask-4."""
        result = built.ask("Acme", FakeLLM(answerable=False))

        assert result.exit_code == 0
        assert "does not answer this question" in result.output
        assert "Sources:" not in result.output

    def test_an_answer_with_no_surviving_sentence_is_not_shown(self, built) -> None:
        """@AC-ask-2: nothing uncited is ever shown."""
        result = built.ask("Acme", FakeLLM(cite=()))

        assert "does not answer this question" in result.output


class TestFailures:
    def test_nothing_built_yet_says_to_build_first(self, tmp_path, caplog) -> None:
        """@AC-ask-11."""
        setup = Setup(tmp_path)
        setup.deliver(_article(1))
        with patch("src.dailyscout.kb.ask.create_llm") as create_llm:
            result = CliRunner().invoke(
                cli, ["kb", "ask", "Acme", "--config", str(setup.config_path)]
            )

        assert result.exit_code == 1
        assert "Run `dailyscout kb build` first" in caplog.text
        create_llm.assert_not_called()

    def test_a_question_too_long_is_refused_before_anything(self, built, caplog) -> None:
        with patch("src.dailyscout.kb.ask.create_store") as create_store:
            result = CliRunner().invoke(
                cli, ["kb", "ask", "a" * 501, "--config", str(built.config_path)]
            )

        assert result.exit_code == 1
        assert "at most 500" in caplog.text
        create_store.assert_not_called()

    def test_a_provider_without_answering_is_reported(self, built, caplog) -> None:
        result = built.ask("Acme", NoAnswering())

        assert result.exit_code == 1
        assert "NoAnswering does not support asking" in caplog.text

    def test_a_failed_call_is_one_line_and_exit_1(self, built, caplog) -> None:
        result = built.ask("Acme", FakeLLM(fail=True))

        assert result.exit_code == 1
        assert "Asking the model failed: provider timed out" in caplog.text

    def test_an_invalid_configuration_exits_1(self, tmp_path) -> None:
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"kb_ask_max_articles": 0}))

        result = CliRunner().invoke(cli, ["kb", "ask", "q", "--config", str(path)])

        assert result.exit_code == 1

    def test_asking_changes_no_article_citation_or_page(self, built) -> None:
        """Asking writes only its usage to the ledger (ADR-0026)."""
        import sqlite3

        def tables() -> dict[str, list]:
            connection = sqlite3.connect(built.store_path)
            names = [
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
                )
            ]
            dump = {
                name: connection.execute(f"SELECT * FROM {name}").fetchall()  # noqa: S608
                for name in names
                if name not in ("usage_ledger", "sqlite_sequence")
            }
            connection.close()
            return dump

        before = tables()
        pages = {p: p.read_bytes() for p in built.store_path.parent.rglob("*.md")}

        built.ask("Acme")

        assert tables() == before
        assert {p: p.read_bytes() for p in built.store_path.parent.rglob("*.md")} == pages


class TestHostileText:
    """@AC-ask-7."""

    def test_control_characters_never_reach_the_terminal(self, tmp_path) -> None:
        setup = Setup(tmp_path)
        setup.deliver(
            _article(
                1,
                title="Acme\x1b[2J\x1b]8;;https://evil.example\x07click\x1b]8;;\x07\x9b31m",
                source="Wire\r\x08",
            )
        )
        setup.build()

        class Hostile(FakeLLM):
            def answer_question(self, question, articles, config):
                return KBAnswer(
                    articles, True, [AnswerSentence("Fine\x1b[31m red\x00.", (1,))]
                )

        result = setup.ask("Acme", Hostile())

        assert result.exit_code == 0
        for ch in result.output:
            assert ch == "\n" or ord(ch) >= 32 and not 0x7F <= ord(ch) <= 0x9F, repr(ch)
        assert "Fine[31m red." in result.output

    def test_a_link_that_is_not_http_is_not_printed(self, tmp_path) -> None:
        setup = Setup(tmp_path)
        ORGS[9] = "Acme"
        setup.deliver(_article(9, link="javascript:alert(9)/9"))
        setup.build()

        result = setup.ask("Acme")

        assert "[1] Story 9 — Wire" in result.output
        assert "javascript:" not in result.output


def test_plain_keeps_text_on_one_line() -> None:
    assert plain("a\nb\tc\x1b[0m  d") == "a b c[0m d"


def test_the_command_is_documented_in_help() -> None:
    result = CliRunner().invoke(cli, ["kb", "--help"])

    assert "ask" in result.output and "build" in result.output

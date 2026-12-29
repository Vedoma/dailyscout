# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""``dailyscout kb serve`` (TASK-051, ADR-0024 The MCP server).

Derived from docs/spec/behavior/knowledge-base-asking.feature. A real store and
a real build; an MCP client talks to the server in process, through the SDK.
"""

import hashlib
import json
import sys
from pathlib import Path
from unittest.mock import patch

import anyio
import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.kb import serve
from src.dailyscout.kb.ask import NOTHING, plain, render_text
from src.dailyscout.kb.ask import ask as ask_directly
from src.dailyscout.kb.ask import search as search_directly
from src.dailyscout.kb.render import render_for_config
from src.dailyscout.llm.base import (
    AnswerSentence,
    ArticleMentions,
    KBAnswer,
    LLMAdapter,
    OrganisationMention,
)
from src.dailyscout.models import NewsArticle
from src.dailyscout.store.sqlite import SQLiteArticleStore

mcp_client = pytest.importorskip("mcp.client")


class FakeLLM(LLMAdapter):
    """Extracts 'Acme' from every article; answers by citing the first."""

    def __init__(self) -> None:
        self.calls = 0

    def filter_and_categorize(self, articles, config):  # pragma: no cover
        return articles

    def generate_summaries(self, articles, config):  # pragma: no cover
        return articles

    def extract_mentions(self, articles, config):
        return [
            ArticleMentions(a, [OrganisationMention("Acme", f"Acme in {a.title}.")], ["payments"])
            for a in articles
        ]

    def answer_question(self, question, articles, config):
        self.calls += 1
        return KBAnswer(articles, True, [AnswerSentence("Acme did\x1b[31m things.", (1,))])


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


@pytest.fixture()
def config(tmp_path) -> dict:
    config = {
        "store_path": str(tmp_path / "articles.db"),
        "batch_sleep_seconds": 0,
        "kb_min_mentions": 1,
        "profile": {"interests": ["payments"]},
    }
    store = SQLiteArticleStore(path=config["store_path"])
    store.open({})
    store.record_delivery([_article(1), _article(2, title="Second\x1b]8;;x\x07")])
    store.close()
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    from src.dailyscout.kb.build import main as build_main

    with patch("src.dailyscout.kb.build.create_llm", return_value=FakeLLM()):
        assert build_main(str(path)) == 0
    return config


def _call(config: dict, tool: str, arguments: dict, llm: LLMAdapter | None = None):
    """Call *tool* through a real MCP client connected in process."""

    async def run():
        server = serve.build_server(config)
        async with mcp_client.Client(server) as client:
            return await client.call_tool(tool, arguments)

    with patch("src.dailyscout.kb.ask.create_llm", return_value=llm or FakeLLM()):
        return anyio.run(run)


def _tools(config: dict):
    async def run():
        async with mcp_client.Client(serve.build_server(config)) as client:
            return await client.list_tools()

    return anyio.run(run)


def _fingerprint(tmp_path: Path) -> dict[str, str]:
    return {
        str(p.relative_to(tmp_path)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(tmp_path.rglob("*"))
        if p.is_file()
    }


class TestTools:
    def test_five_read_only_tools_that_frame_results_as_data(self, config) -> None:
        tools = {t.name: t for t in _tools(config).tools}

        assert set(tools) == {"search", "read_page", "trends", "impact", "ask"}
        for tool in tools.values():
            assert serve.UNTRUSTED in tool.description
            assert tool.annotations.read_only_hint is True
            assert tool.annotations.destructive_hint is False

    def test_search_returns_what_kb_ask_would_select_with_no_model(self, config) -> None:
        """@AC-ask-8."""
        with patch("src.dailyscout.kb.ask.create_llm") as create_llm:
            result = _call(config, "search", {"query": "Acme"})

        create_llm.assert_not_called()
        assert not result.is_error
        articles = result.structured_content["articles"]
        store = SQLiteArticleStore(path=config["store_path"])
        store.open({})
        expected = search_directly(store, config, "Acme")
        store.close()
        assert [a["link"] for a in articles] == [d.citation.link for d in expected]
        first = articles[0]
        assert set(first) == {
            "number", "title", "link", "source", "delivered",
            "statements", "themes", "summary", "reason",
            "topics", "places", "areas", "was_delivered",
        }
        assert first["statements"][0]["organisation"] == "Acme"
        assert first["themes"] == ["payments"]

    def test_search_limit_cannot_exceed_the_configured_bound(self, config) -> None:
        bounded = {**config, "kb_ask_max_articles": 1}

        result = _call(bounded, "search", {"query": "Acme", "limit": 50})

        assert len(result.structured_content["articles"]) == 1

    def test_read_page_returns_the_bytes_kb_build_writes(self, config, tmp_path) -> None:
        """@AC-ask-8."""
        written = (tmp_path / "knowledge-base" / "organisations" / "acme.md").read_text()

        result = _call(config, "read_page", {"path": "organisations/acme.md"})

        assert result.structured_content == {
            "path": "organisations/acme.md",
            "markdown": written,
        }

    def test_ask_returns_the_cited_answer_kb_ask_would_print(self, config) -> None:
        """@AC-ask-8: the same answer, as data."""
        llm = FakeLLM()

        result = _call(config, "ask", {"question": "What did Acme do?"}, llm)

        content = result.structured_content
        assert llm.calls == 1
        assert content["status"] == "answered"
        assert content["sentences"] == [{"text": "Acme did[31m things.", "sources": [1]}]
        assert content["sources"][0]["link"].startswith("https://ex.com/")
        store = SQLiteArticleStore(path=config["store_path"])
        store.open({})
        with patch("src.dailyscout.kb.ask.create_llm", return_value=FakeLLM()):
            printed = render_text(ask_directly(store, config, "What did Acme do?"))
        store.close()
        assert plain(content["sentences"][0]["text"]) in printed

    def test_ask_with_nothing_matching_calls_no_model(self, config) -> None:
        with patch("src.dailyscout.kb.ask.create_llm") as create_llm:
            result = _call(config, "ask", {"question": "quantum annealing"})

        create_llm.assert_not_called()
        assert result.structured_content["status"] == "nothing"
        assert result.structured_content["message"] == NOTHING

    def test_errors_are_tool_errors_in_one_line(self, config) -> None:
        result = _call(config, "ask", {"question": "a" * 501})

        assert result.is_error
        assert "at most 500" in result.content[0].text

    def test_no_control_character_reaches_a_client(self, config) -> None:
        """@AC-ask-7."""
        result = _call(config, "search", {"query": "Second"})

        text = json.dumps(result.structured_content, ensure_ascii=False)
        assert "\x1b" not in text and "\x07" not in text


class TestReadOnly:
    """@AC-ask-9."""

    @pytest.mark.parametrize(
        "path",
        [
            "notes/mine.md",
            "../articles.db",
            "/etc/passwd",
            ".dailyscout-kb.json",
            "organisations/../../config.json",
            "",
            "index.md\x00",
        ],
    )
    def test_read_page_never_reaches_the_filesystem(self, config, tmp_path, path) -> None:
        notes = tmp_path / "knowledge-base" / "notes"
        notes.mkdir()
        (notes / "mine.md").write_text("secret")

        result = _call(config, "read_page", {"path": path})

        assert result.is_error
        assert "Read index.md" in result.content[0].text
        assert "secret" not in result.content[0].text

    def test_no_tool_changes_any_file(self, config, tmp_path) -> None:
        (tmp_path / "knowledge-base" / "notes").mkdir()
        (tmp_path / "knowledge-base" / "notes" / "mine.md").write_text("mine")
        before = _fingerprint(tmp_path)

        _call(config, "search", {"query": "Acme"})
        _call(config, "read_page", {"path": "index.md"})
        _call(config, "ask", {"question": "Acme?"})
        _call(config, "read_page", {"path": "../articles.db"})

        assert _fingerprint(tmp_path) == before


class TestCommand:
    def test_without_the_extra_it_names_the_install_command(self, tmp_path, caplog) -> None:
        """@AC-ask-10: before opening anything."""
        with patch.dict(sys.modules, {"mcp": None, "mcp.server.mcpserver": None}):
            with patch("src.dailyscout.kb.serve.load_config") as load_config:
                result = CliRunner().invoke(cli, ["kb", "serve"])

        assert result.exit_code == 1
        assert 'pip install "dailyscout[mcp]"' in caplog.text
        load_config.assert_not_called()

    def test_other_commands_work_without_the_extra(self, tmp_path) -> None:
        with patch.dict(sys.modules, {"mcp": None}):
            result = CliRunner().invoke(cli, ["check", "--config", str(tmp_path / "none.json")])

        assert "mcp" not in result.output.lower()

    def test_an_invalid_configuration_exits_1_before_serving(self, tmp_path) -> None:
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"kb_ask_max_articles": 0}))

        with patch.object(serve, "build_server") as build_server:
            result = CliRunner().invoke(cli, ["kb", "serve", "--config", str(path)])

        assert result.exit_code == 1
        build_server.assert_not_called()

    def test_it_serves_over_stdio(self, config, tmp_path) -> None:
        path = tmp_path / "config.json"
        with patch.object(serve, "build_server") as build_server:
            result = CliRunner().invoke(cli, ["kb", "serve", "--config", str(path)])

        assert result.exit_code == 0
        build_server.return_value.run.assert_called_once_with(transport="stdio")

    def test_the_command_is_listed(self) -> None:
        assert "serve" in CliRunner().invoke(cli, ["kb", "--help"]).output


def test_every_tool_shows_the_same_pages_as_a_build(config) -> None:
    store = SQLiteArticleStore(path=config["store_path"])
    store.open({})
    files = render_for_config(store.kb_snapshot(), config)
    store.close()

    for path, content in files.items():
        assert _call(config, "read_page", {"path": path}).structured_content["markdown"] == content

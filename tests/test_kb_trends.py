# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""``dailyscout kb trends`` and the MCP ``trends`` tool (TASK-101, ADR-0032 §6–7).

@AC-research-7: what is rising is counted, with both counts and the latest
articles, and no model is called. @AC-research-8: narrowed by words and by area.
@AC-research-9: the MCP tool returns the same, read-only.
"""

import json
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.kb.select import KBDocument
from src.dailyscout.kb.trends import as_data, render_text, trends
from src.dailyscout.store.base import KBCitation, KBMention
from src.dailyscout.store.sqlite import SQLiteArticleStore

NOW = datetime(2026, 12, 17, 12, tzinfo=timezone.utc)
WINDOW = timedelta(days=30)


def _doc(n: int, days_ago: float, topics=(), orgs=(), places=(), title=None) -> KBDocument:
    citation = KBCitation(
        link=f"https://ex.com/{n}",
        title=title or f"Story {n}",
        source="Wire",
        published="",
        delivered_at=(NOW - timedelta(days=days_ago)).isoformat(),
        delivered=n % 2 == 0,
    )
    return KBDocument(
        citation,
        statements=[(o, f"{o} acts.") for o in orgs],
        topics=[(t, f"About {t}.") for t in topics],
        places=[(p, f"In {p}.") for p in places],
    )


# telemedicine: 3 recent, 1 earlier (+2). wearables: 2 recent, 0 earlier (+2).
# x-rays: 2 recent, 4 earlier (-2). gene therapy: 1 recent, not listed.
DOCS = [
    _doc(1, 1, ["telemedicine", "wearables"], ["Acme"], ["Germany"]),
    _doc(2, 2, ["Telemedicine"], ["Acme"], ["Japan"]),
    _doc(3, 3, ["telemedicine", "x-rays"], [], ["France"]),
    _doc(4, 5, ["wearables", "x-rays"]),
    _doc(5, 6, ["gene therapy"]),
    _doc(6, 40, ["telemedicine", "x-rays"], ["Acme"]),
    _doc(7, 45, ["x-rays"]),
    _doc(8, 50, ["x-rays"]),
    _doc(9, 55, ["x-rays"]),
    _doc(10, 70, ["telemedicine"] * 1),  # outside both windows
]


class TestCounting:
    def test_ranked_by_rise_then_recent_count_then_name(self) -> None:
        """@AC-research-7."""
        report = trends(DOCS, NOW, WINDOW)

        assert [(t.name, t.recent, t.earlier, t.rise) for t in report.topics] == [
            ("telemedicine", 3, 1, 2),
            ("wearables", 2, 0, 2),
            ("x-rays", 2, 4, -2),
        ]
        assert report.counted == 9

    def test_each_trend_lists_its_latest_articles_newest_first(self) -> None:
        report = trends(DOCS, NOW, WINDOW)
        assert [d.citation.link for d in report.topics[0].latest] == [
            "https://ex.com/1",
            "https://ex.com/2",
            "https://ex.com/3",
        ]

    def test_organisations_are_counted_too(self) -> None:
        report = trends(DOCS, NOW, WINDOW)
        assert [(t.name, t.recent, t.earlier) for t in report.organisations] == [
            ("Acme", 2, 1)
        ]

    def test_a_name_repeated_in_one_article_counts_once(self) -> None:
        docs = [_doc(1, 1, ["ai", "AI"]), _doc(2, 2, ["ai"])]
        assert [(t.recent) for t in trends(docs, NOW, WINDOW).topics] == [2]

    def test_the_limit_applies_to_each_list(self) -> None:
        assert len(trends(DOCS, NOW, WINDOW, limit=1).topics) == 1

    def test_the_result_does_not_depend_on_the_order_of_the_documents(self) -> None:
        assert as_data(trends(DOCS, NOW, WINDOW)) == as_data(
            trends(list(reversed(DOCS)), NOW, WINDOW)
        )


class TestNarrowing:
    """@AC-research-8."""

    def test_about_counts_only_the_articles_its_words_select(self) -> None:
        report = trends(DOCS, NOW, WINDOW, about="wearables")
        assert [t.name for t in report.topics] == ["wearables"]
        assert report.counted == 2

    def test_area_counts_only_the_articles_concerning_it(self) -> None:
        report = trends(DOCS, NOW, WINDOW, area="Europe")
        assert report.counted == 2
        assert [(t.name, t.recent) for t in report.topics] == [("telemedicine", 2)]


class TestText:
    def test_counts_and_rises_are_numbers(self) -> None:
        text = render_text(trends(DOCS, NOW, WINDOW))
        assert "1. telemedicine — 3 article(s), 1 before (+2)" in text
        assert "3. x-rays — 2 article(s), 4 before (-2)" in text
        assert "   - Story 2 — Wire, delivered 2026-12-15" in text
        assert "   - Story 1 — Wire, read 2026-12-16" in text
        assert "\x1b" not in text

    def test_nothing_risen_says_so(self) -> None:
        text = render_text(trends([_doc(1, 1, ["a"])], NOW, WINDOW))
        assert "Nothing has risen" in text

    def test_control_characters_from_the_store_are_removed(self) -> None:
        docs = [_doc(n, n, ["evil\x1b[31m"], title="T\x1b]8;;x\x07") for n in (1, 2)]
        assert "\x1b" not in render_text(trends(docs, NOW, WINDOW))


@pytest.fixture()
def config_path(tmp_path) -> str:
    path = str(tmp_path / "articles.db")
    store = SQLiteArticleStore(path=path)
    store.open({})
    connection = store._require_connection()
    with connection:
        connection.execute("INSERT INTO kb_builds (finished_at) VALUES ('t')")
        for n, days, topic in [(1, 1, "telemedicine"), (2, 2, "telemedicine"), (3, 40, "x")]:
            when = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
            connection.execute(
                "INSERT INTO kb_citations (link, title, source, published, delivered_at) "
                "VALUES (?, ?, 'Wire', '', ?)",
                (f"https://ex.com/{n}", f"Story {n}", when),
            )
    store.kb_record_build("t", [], [])
    with connection:
        connection.executemany(
            "INSERT INTO kb_mentions VALUES (?, 'topic', ?, 'About it.', 1)",
            [("https://ex.com/1", "telemedicine"), ("https://ex.com/2", "telemedicine")],
        )
    store.close()
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"store_path": path}))
    return str(config)


class TestCommand:
    def test_it_prints_what_is_rising_and_calls_no_model(self, config_path) -> None:
        """@AC-research-7."""
        with patch("src.dailyscout.plugins.create_llm") as create_llm:
            result = CliRunner().invoke(
                cli, ["kb", "trends", "--config", config_path, "--since", "30d"]
            )
        assert result.exit_code == 0, result.output
        assert "1. telemedicine — 2 article(s), 0 before (+2)" in result.output
        create_llm.assert_not_called()

    def test_an_unknown_area_or_a_bad_window_is_refused(self, config_path) -> None:
        runner = CliRunner()
        bad_area = runner.invoke(cli, ["kb", "trends", "--config", config_path, "--area", "Mars"])
        bad_since = runner.invoke(
            cli, ["kb", "trends", "--config", config_path, "--since", "soon"]
        )
        assert bad_area.exit_code == 2 and "Mars" in bad_area.output
        assert bad_since.exit_code == 2 and "Cannot understand the period" in bad_since.output

    def test_an_area_is_matched_ignoring_case(self, config_path) -> None:
        result = CliRunner().invoke(
            cli, ["kb", "trends", "--config", config_path, "--area", "europe"]
        )
        assert result.exit_code == 0
        assert "Rising in Europe" in result.output

    def test_without_a_knowledge_base_it_says_how_to_build_one(self, tmp_path) -> None:
        config = tmp_path / "config.json"
        config.write_text(json.dumps({"store_path": str(tmp_path / "s.db")}))
        result = CliRunner().invoke(cli, ["kb", "trends", "--config", str(config)])
        assert result.exit_code == 1


mcp_client = pytest.importorskip("mcp.client")


def test_the_mcp_tool_returns_the_same_counts_read_only(config_path) -> None:
    """@AC-research-9."""
    import anyio

    from src.dailyscout.kb import serve

    config = json.loads(open(config_path).read())
    before = open(config["store_path"], "rb").read()

    async def run():
        async with mcp_client.Client(serve.build_server(config)) as client:
            return await client.call_tool("trends", {"since_days": 30})

    result = anyio.run(run)

    assert not result.is_error
    data = result.structured_content
    assert data["topics"][0] | {"latest": None} == {
        "name": "telemedicine",
        "recent": 2,
        "earlier": 0,
        "rise": 2,
        "latest": None,
    }
    assert open(config["store_path"], "rb").read() == before


def test_the_mcp_tool_refuses_an_unknown_area(config_path) -> None:
    import anyio

    from src.dailyscout.kb import serve

    config = json.loads(open(config_path).read())

    async def run():
        async with mcp_client.Client(serve.build_server(config)) as client:
            return await client.call_tool("trends", {"area": "Mars"})

    assert anyio.run(run).is_error

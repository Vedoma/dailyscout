# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Topic and area pages (TASK-100, ADR-0031 What is rendered).

@AC-kbinfo-7: a topic named by enough articles gets a page, each area with an
article gets one, and the index links both. Rendering is pure, so these tests
build snapshots by hand.
"""

import json

from src.dailyscout.kb.build import MANIFEST, write_files
from src.dailyscout.kb.render import render
from src.dailyscout.store.base import KBBuild, KBCitation, KBMention, KBSnapshot


def _citation(n: int, day: int, delivered: bool = True) -> KBCitation:
    return KBCitation(
        link=f"https://ex.com/{n}",
        title=f"Story {n}",
        source="Wire",
        published="",
        delivered_at=f"2026-12-{day:02d}T08:00:00+00:00",
        build_id=1,
        delivered=delivered,
    )


def _snapshot(mentions: list[KBMention], citations=None) -> KBSnapshot:
    citations = citations or [_citation(n, n) for n in (1, 2, 3)]
    return KBSnapshot(citations=citations, mentions=mentions, builds=[KBBuild(1, "t")])


def _topic(n: int, name: str, statement: str = "") -> KBMention:
    return KBMention(f"https://ex.com/{n}", "topic", name, statement or f"{name} in {n}.", 1)


def _place(n: int, name: str, statement: str = "") -> KBMention:
    return KBMention(f"https://ex.com/{n}", "place", name, statement or f"{n} there.", 1)


class TestTopicPages:
    def test_a_topic_at_the_threshold_gets_a_page_newest_first(self) -> None:
        """@AC-kbinfo-7."""
        files = render(
            _snapshot([_topic(1, "Telemedicine"), _topic(3, "telemedicine"), _topic(2, "x")]),
            min_mentions=2,
        )

        page = files["topics/telemedicine.md"]
        assert page.index("telemedicine in 3.") < page.index("Telemedicine in 1.")
        assert "Topic · 2 articles" in page
        assert "topics/x.md" not in files

    def test_topics_are_grouped_ignoring_case_and_spacing(self) -> None:
        files = render(
            _snapshot(
                [
                    _topic(1, "canine  vaccines"),
                    _topic(2, "Canine vaccines"),
                    _topic(3, "Canine vaccines"),
                ]
            ),
            min_mentions=3,
        )
        assert "# Canine vaccines" in files["topics/canine-vaccines.md"]

    def test_topic_text_is_escaped(self) -> None:
        files = render(
            _snapshot([_topic(1, "<b>AI</b>", "[click](javascript:x)")]), min_mentions=1
        )
        page = files["topics/b-ai-b.md"]
        assert "# &lt;b&gt;AI&lt;/b&gt;" in page
        assert "- \\[click\\](javascript:x)" in page  # a bracket, not a link


class TestAreaPages:
    def test_each_area_with_an_article_gets_a_page_with_its_places(self) -> None:
        """@AC-kbinfo-7."""
        files = render(
            _snapshot(
                [
                    _place(1, "Germany", "A test was approved."),
                    _place(2, "France"),
                    _place(3, "Germany"),
                    _place(3, "Japan"),
                ]
            )
        )

        europe = files["areas/europe.md"]
        assert "Area · 3 articles" in europe
        assert europe.index("- Germany — 2 articles") < europe.index("- France — 1 article")
        assert "Germany: A test was approved." in europe
        assert "areas/asia-pacific.md" in files

    def test_a_place_with_no_area_gets_no_page(self) -> None:
        files = render(_snapshot([_place(1, "Atlantis")]))
        assert not [f for f in files if f.startswith("areas/")]

    def test_the_index_lists_topics_and_areas_in_area_order(self) -> None:
        """@AC-kbinfo-7: the index links both."""
        files = render(
            _snapshot([_topic(1, "telemedicine"), _place(1, "Japan"), _place(2, "Spain")]),
            min_mentions=1,
        )
        index = files["index.md"]
        assert "## Topics" in index and "(topics/telemedicine.md)" in index
        assert index.index("(areas/europe.md)") < index.index("(areas/asia-pacific.md)")


class TestKeptArticles:
    def test_a_kept_article_is_read_not_delivered(self) -> None:
        citations = [_citation(1, 1), _citation(2, 2, delivered=False)]
        files = render(
            _snapshot([_topic(1, "t"), _topic(2, "t")], citations), min_mentions=1
        )
        page = files["topics/t.md"]
        assert "Wire, delivered 2026-12-01" in page
        assert "Wire, read 2026-12-02" in page
        assert "from 2 articles, 1 of them read but not delivered" in files["index.md"]

    def test_with_every_article_delivered_the_index_reads_as_before(self) -> None:
        files = render(_snapshot([]))
        assert "Built by Daily Scout from 3 delivered articles." in files["index.md"]


def test_rendering_is_deterministic() -> None:
    mentions = [_topic(1, "b"), _topic(2, "a"), _place(1, "Kenya"), _place(2, "Peru")]
    assert render(_snapshot(mentions), min_mentions=1) == render(
        _snapshot(list(reversed(mentions))), min_mentions=1
    )


def test_a_format_one_manifest_from_an_earlier_build_is_honoured(tmp_path) -> None:
    (tmp_path / "index.md").write_text("old")
    (tmp_path / MANIFEST).write_text(json.dumps({"format": 1, "files": ["index.md"]}))

    written, _ = write_files(tmp_path, {"index.md": "new", "topics/t.md": "page"})

    assert written == 2
    assert json.loads((tmp_path / MANIFEST).read_text())["format"] == 2

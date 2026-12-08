# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Rendering the knowledge base (TASK-041, ADR-0023 What is rendered).

Derived from docs/spec/behavior/knowledge-base.feature; each test names the
@AC-kb id it covers.
"""

import re

import pytest

from src.dailyscout.kb.render import render, render_for_config
from src.dailyscout.store.base import KBBuild, KBCitation, KBMention, KBSnapshot

B1 = KBBuild(1, "2026-10-31T09:00:00+00:00")
B2 = KBBuild(2, "2026-11-30T09:00:00+00:00")


def cite(n: int, day: str, build: int = 1, **kwargs) -> KBCitation:
    fields = dict(
        link=f"https://ex.com/{n}",
        title=f"Story {n}",
        source="Wire",
        published="",
        delivered_at=f"{day}T08:00:00+00:00",
        build_id=build,
    )
    fields.update(kwargs)
    return KBCitation(**fields)


def org(n: int, name: str, statement: str, build: int = 1) -> KBMention:
    return KBMention(f"https://ex.com/{n}", "organisation", name, statement, build)


def theme(n: int, name: str, build: int = 1) -> KBMention:
    return KBMention(f"https://ex.com/{n}", "theme", name, "", build)


@pytest.fixture()
def snapshot() -> KBSnapshot:
    return KBSnapshot(
        citations=[
            cite(1, "2026-10-01"),
            cite(2, "2026-10-05"),
            cite(3, "2026-11-02", build=2),
            cite(4, "2026-11-03", build=2),
        ],
        mentions=[
            org(1, "Acme", "Acme grew."),
            org(2, "ACME", "Acme hired."),
            org(3, "Acme", "Acme sold a unit.", build=2),
            org(3, "Beta Bank", "Beta got a licence.", build=2),
            org(4, "Gamma", "Gamma launched.", build=2),
            theme(2, "payments"),
            theme(3, "payments", build=2),
            theme(4, "crypto", build=2),  # not a current interest
        ],
        builds=[B1, B2],
    )


def build(snapshot, **kwargs):
    settings = dict(min_mentions=3, watch=["beta bank"], interests=["payments", "AI"])
    settings.update(kwargs)
    return render(snapshot, **settings)


def statements(page: str) -> list[str]:
    return [line[2:] for line in page.splitlines() if line.startswith("- ")]


class TestOrganisationPages:
    """@AC-kb-1."""

    def test_a_recurring_organisation_has_one_page_newest_first(self, snapshot) -> None:
        files = build(snapshot)
        assert statements(files["organisations/acme.md"]) == [
            "Acme sold a unit.",
            "Acme hired.",
            "Acme grew.",
        ]

    def test_names_are_matched_ignoring_case_and_titled_by_the_commonest_spelling(
        self, snapshot
    ) -> None:
        files = build(snapshot)
        assert "# Acme\n" in files["organisations/acme.md"]
        assert not any("ACME" in path for path in files)

    def test_a_watched_organisation_has_a_page_from_one_mention(self, snapshot) -> None:
        files = build(snapshot)
        assert statements(files["organisations/beta-bank.md"]) == ["Beta got a licence."]
        assert "# Beta Bank\n" in files["organisations/beta-bank.md"]

    def test_an_organisation_below_the_threshold_has_no_page(self, snapshot) -> None:
        assert "organisations/gamma.md" not in build(snapshot)
        assert "organisations/gamma.md" in build(snapshot, min_mentions=1)

    def test_aliases_are_not_merged(self) -> None:
        snap = KBSnapshot(
            citations=[cite(1, "2026-10-01"), cite(2, "2026-10-02")],
            mentions=[org(1, "Acme", "a"), org(2, "Acme Corp", "b")],
            builds=[B1],
        )
        files = render(snap, min_mentions=1)
        assert {"organisations/acme.md", "organisations/acme-corp.md"} <= set(files)

    def test_slugs_are_ascii_and_collisions_get_a_suffix_in_name_order(self) -> None:
        snap = KBSnapshot(
            citations=[cite(n, "2026-10-01") for n in (1, 2, 3, 4)],
            mentions=[
                org(1, "Société Générale", "a"),
                org(2, "A.B.", "b"),
                org(3, "A B", "c"),
                org(4, "腾讯", "d"),
            ],
            builds=[B1],
        )
        files = render(snap, min_mentions=1)
        assert "organisations/societe-generale.md" in files
        assert "# A B\n" in files["organisations/a-b.md"]
        assert "# A.B.\n" in files["organisations/a-b-2.md"]
        assert "organisations/page.md" in files


class TestCitations:
    """@AC-kb-2, @AC-kb-8."""

    def test_every_statement_is_followed_by_its_article(self, snapshot) -> None:
        page = build(snapshot)["organisations/acme.md"].splitlines()
        for i, line in enumerate(page):
            if line.startswith("- "):
                assert re.fullmatch(
                    r"  — \[Story \d\]\(https://ex\.com/\d\), Wire, delivered 2026-\d\d-\d\d",
                    page[i + 1],
                ), page[i + 1]

    def test_hostile_text_stays_text(self) -> None:
        snap = KBSnapshot(
            citations=[
                cite(
                    1,
                    "2026-10-01",
                    title="Win [prizes](http://evil.example) ![x](http://img)",
                    source="<script>alert(1)</script>",
                )
            ],
            mentions=[org(1, "Evil <b>Corp</b>", "Click [here](http://evil.example)\n# now")],
            builds=[B1],
        )
        files = render(snap, min_mentions=1)
        text = "\n".join(files.values())

        # A link needs an unescaped "](": every one the text tried is escaped.
        assert not re.search(r"(?<!\\)\]\(http://(evil\.example|img)", text)
        assert "\\](http://evil.example)" in text
        assert "<script>" not in text and "<b>" not in text
        assert "\n# now" not in text
        assert "](https://ex.com/1)" in text  # the article link itself is live

    def test_a_non_web_link_is_never_live(self) -> None:
        snap = KBSnapshot(
            citations=[cite(1, "2026-10-01", link="javascript:alert(1)")],
            mentions=[
                KBMention("javascript:alert(1)", "organisation", "Acme", "Acme grew.", 1)
            ],
            builds=[B1],
        )
        text = "\n".join(render(snap, min_mentions=1).values())
        assert "javascript:" not in text.replace("Story 1", "")
        assert "Story 1, Wire" in text


class TestDeterminism:
    """@AC-kb-3."""

    def test_the_same_snapshot_renders_the_same_bytes(self, snapshot) -> None:
        assert build(snapshot) == build(snapshot)

    def test_input_order_does_not_matter(self, snapshot) -> None:
        shuffled = KBSnapshot(
            citations=list(reversed(snapshot.citations)),
            mentions=list(reversed(snapshot.mentions)),
            builds=list(reversed(snapshot.builds)),
        )
        assert build(shuffled) == build(snapshot)

    def test_files_are_returned_in_path_order(self, snapshot) -> None:
        paths = list(build(snapshot))
        assert paths == sorted(paths)


class TestChangeLog:
    """@AC-kb-6."""

    def test_each_build_names_pages_created_and_changed_and_their_articles(
        self, snapshot
    ) -> None:
        log = build(snapshot)["changelog.md"]
        second, first = log.split("## Build 2")[1].split("## Build 1")

        assert "2 articles extracted." in second
        created2, changed2 = second.split("Changed:")
        assert "[Beta Bank](organisations/beta-bank.md) — from [Story 3]" in created2
        assert "[2026-11](timeline/2026-11.md) — from [Story 3](https://ex.com/3), [Story 4]" in created2
        assert "[Acme](organisations/acme.md) — from [Story 3]" in created2
        assert "[payments](themes/payments.md) — from [Story 3]" in changed2
        assert "acme.md" not in changed2

        assert "2 articles extracted." in first
        assert "[payments](themes/payments.md) — from [Story 2]" in first
        assert "acme.md" not in first  # two mentions: below the threshold of three

    def test_a_page_is_created_in_the_build_that_crosses_the_threshold(self, snapshot) -> None:
        log = build(snapshot, min_mentions=2)["changelog.md"]
        second, first = log.split("## Build 2")[1].split("## Build 1")
        assert "[Acme](organisations/acme.md) — from [Story 1](https://ex.com/1), [Story 2]" in first
        assert "[Acme](organisations/acme.md) — from [Story 3]" in second.split("Changed:")[1]

    def test_newest_build_first_with_its_time(self, snapshot) -> None:
        log = build(snapshot)["changelog.md"]
        assert log.index("## Build 2 — 2026-11-30T09:00:00+00:00") < log.index(
            "## Build 1 — 2026-10-31T09:00:00+00:00"
        )


class TestThemes:
    """@AC-kb-9."""

    def test_each_matched_interest_has_a_page(self, snapshot) -> None:
        files = build(snapshot)
        page = files["themes/payments.md"]
        assert [line.split(",")[0] for line in statements(page)] == [
            "[Story 3](https://ex.com/3)",
            "[Story 2](https://ex.com/2)",
        ]

    def test_an_unmatched_interest_and_a_former_interest_have_none(self, snapshot) -> None:
        files = build(snapshot)
        assert "themes/ai.md" not in files
        assert "themes/crypto.md" not in files

    def test_without_interests_no_theme_pages_are_written(self, snapshot) -> None:
        files = build(snapshot, interests=[])
        assert not any(path.startswith("themes/") for path in files)


class TestTimeline:
    """@AC-kb-10."""

    def test_a_page_per_month_linking_the_pages_that_cite_each_article(
        self, snapshot
    ) -> None:
        files = build(snapshot)
        october = files["timeline/2026-10.md"].splitlines()
        assert october[october.index("- [Story 2](https://ex.com/2), Wire, delivered 2026-10-05") + 1] == (
            "  — [Acme](../organisations/acme.md), [payments](../themes/payments.md)"
        )

    def test_an_article_citing_no_page_is_still_listed(self, snapshot) -> None:
        november = build(snapshot)["timeline/2026-11.md"]
        line = "- [Story 4](https://ex.com/4), Wire, delivered 2026-11-03"
        assert line in november
        following = november.split(line)[1].splitlines()
        assert len(following) < 2 or not following[1].startswith("  —")

    def test_a_malformed_delivery_date_cannot_become_a_path(self) -> None:
        snap = KBSnapshot(
            citations=[cite(1, "x", delivered_at="../../etc/passwd")],
            mentions=[],
            builds=[B1],
        )
        files = render(snap)
        assert "timeline/undated.md" in files
        assert not any(".." in path for path in files)


class TestIndex:
    def test_the_index_lists_pages_and_months_with_counts(self, snapshot) -> None:
        index = build(snapshot)["index.md"]
        assert "Built by Daily Scout from 4 delivered articles." in index
        assert "- [Acme](organisations/acme.md) — 3 articles" in index
        assert "- [Beta Bank](organisations/beta-bank.md) — 1 article" in index
        assert "- [payments](themes/payments.md) — 2 articles" in index
        assert index.index("[2026-11]") < index.index("[2026-10]")

    def test_every_generated_page_says_so(self, snapshot) -> None:
        for content in build(snapshot).values():
            assert content.startswith("<!-- Written by `dailyscout kb build`.")


def test_nothing_cited_renders_nothing() -> None:
    """@AC-kb-11, the renderer's half."""
    assert render(KBSnapshot()) == {}


def test_settings_come_from_the_config(snapshot) -> None:
    config = {
        "kb_min_mentions": 1,
        "profile": {"watch": ["Beta Bank"], "interests": ["payments"]},
    }
    files = render_for_config(snapshot, config)
    assert "organisations/gamma.md" in files
    assert "themes/payments.md" in files

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Planned selection and figures (TASK-103, ADR-0032 2. Selecting; 3. Figures).

@AC-research-1: the plan's terms find articles in other words, below the
question's own. @AC-research-3: recent articles first. @AC-research-4: each area
asked about gets its share. @AC-research-5: figures counted from the selection.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from src.dailyscout.kb import ask as asking
from src.dailyscout.kb.figures import describe, figures
from src.dailyscout.kb.select import KBDocument, select
from src.dailyscout.llm.base import AnswerSentence, KBAnswer, LLMAdapter, QuestionPlan
from src.dailyscout.store.base import KBCitation

NOW = datetime(2026, 12, 17, 12, tzinfo=timezone.utc)


def _doc(n: int, days_ago: float = 1, topics=(), places=(), title=None) -> KBDocument:
    return KBDocument(
        KBCitation(
            link=f"https://ex.com/{n}",
            title=title or f"Story {n}",
            source="Wire",
            published="",
            delivered_at=(NOW - timedelta(days=days_ago)).isoformat(),
        ),
        topics=[(t, f"About {t}.") for t in topics],
        places=[(p, f"In {p}.") for p in places],
    )


def _links(docs) -> list[str]:
    return [d.citation.link.rsplit("/", 1)[1] for d in docs]


class TestTerms:
    def test_plan_terms_find_articles_the_question_words_miss(self) -> None:
        """@AC-research-1."""
        docs = [_doc(1, topics=["companion animals"]), _doc(2, topics=["steel"])]
        plan = QuestionPlan(terms=["companion animals"])
        assert select(docs, "pet health", 10) == []
        assert _links(select(docs, "pet health", 10, plan)) == ["1"]

    def test_the_question_s_own_words_outrank_the_plan_s(self) -> None:
        docs = [_doc(1, topics=["veterinary"]), _doc(2, topics=["canine"])]
        plan = QuestionPlan(terms=["veterinary"])
        assert _links(select(docs, "canine", 10, plan)) == ["2", "1"]


class TestRecency:
    def test_recent_articles_come_before_older_ones(self) -> None:
        """@AC-research-3."""
        docs = [_doc(1, 400, ["ai", "ai diagnostics"]), _doc(2, 10, ["ai"])]
        plan = QuestionPlan(terms=["ai"], since_days=365)
        assert _links(select(docs, "ai", 10)) == ["1", "2"]  # better match, older
        assert _links(select(docs, "ai", 10, plan, NOW)) == ["2", "1"]

    def test_older_articles_still_fill_the_remaining_slots(self) -> None:
        docs = [_doc(1, 400, ["ai"]), _doc(2, 10, ["ai"])]
        plan = QuestionPlan(since_days=30)
        assert len(select(docs, "ai", 10, plan, NOW)) == 2


class TestAreaShares:
    """@AC-research-4."""

    # North America's articles match best, so without shares they fill every slot.
    DOCS = [_doc(n, n, ["ai", "ai", "ai"], ["United States"]) for n in range(1, 9)] + [
        _doc(20, 20, ["ai"], ["Germany"]),
        _doc(21, 21, ["ai"], ["Japan"]),
    ]

    def test_without_a_plan_the_busiest_area_takes_every_slot(self) -> None:
        assert set(_links(select(self.DOCS, "ai", 3))) <= {str(n) for n in range(1, 9)}

    def test_each_area_asked_about_gets_its_share(self) -> None:
        plan = QuestionPlan(areas=["Europe", "North America", "Asia-Pacific"])
        chosen = select(self.DOCS, "ai", 3, plan)
        assert sorted(a for d in chosen for a in d.areas) == [
            "Asia-Pacific",
            "Europe",
            "North America",
        ]

    def test_a_focus_area_counts_as_asked(self) -> None:
        plan = QuestionPlan(areas=["North America"], focus_area="Europe")
        chosen = select(self.DOCS, "ai", 2, plan)
        assert {a for d in chosen for a in d.areas} == {"Europe", "North America"}

    def test_slots_an_area_cannot_fill_go_to_the_best_remaining(self) -> None:
        plan = QuestionPlan(areas=["Europe", "Sub-Saharan Africa"])
        assert len(select(self.DOCS, "ai", 4, plan)) == 4

    def test_selection_is_deterministic(self) -> None:
        plan = QuestionPlan(areas=["Europe", "North America"], since_days=15)
        assert _links(select(self.DOCS, "ai", 5, plan, NOW)) == _links(
            select(list(reversed(self.DOCS)), "ai", 5, plan, NOW)
        )


class TestFigures:
    """@AC-research-5."""

    def test_counts_period_areas_and_missing_areas(self) -> None:
        docs = [
            _doc(1, 1, ["telemedicine"], ["Germany"]),
            _doc(2, 3, ["telemedicine", "AI triage"], ["United States", "France"]),
            _doc(3, 30, [], ["Atlantis"]),
        ]
        f = figures(docs, ["Europe", "Latin America and the Caribbean"])

        assert f.articles == 3
        assert (f.earliest, f.latest) == ("2026-11-17", "2026-12-16")
        assert f.by_area == [("Europe", 2), ("North America", 1)]
        assert f.no_area == 1
        assert f.missing == ["Latin America and the Caribbean"]
        assert f.topics == [("telemedicine", 2), ("AI triage", 1)]
        assert describe(f) == (
            "Based on 3 articles read 2026-11-17 to 2026-12-16: Europe 2, "
            "North America 1, no known area 1. No articles concern Latin America "
            "and the Caribbean."
        )

    def test_one_day_reads_as_one_day(self) -> None:
        assert describe(figures([_doc(1, 1)])) == "Based on 1 article read on 2026-12-16."


class Writer(LLMAdapter):
    """Plans nothing; answers with whatever it is told to claim."""

    def filter_and_categorize(self, articles, config):  # pragma: no cover
        return articles

    def generate_summaries(self, articles, config):  # pragma: no cover
        return articles

    def plan_question(self, question, config):
        return QuestionPlan(terms=["telemedicine"], areas=["Europe", "Asia-Pacific"])

    def answer_question(self, question, articles, config):
        return KBAnswer(articles, True, [AnswerSentence("Europe has 99 articles.", (1,))])


def test_figures_come_from_the_selection_not_the_answer(tmp_path) -> None:
    """@AC-research-5: the model cannot change a figure."""
    from src.dailyscout.store.sqlite import SQLiteArticleStore

    store = SQLiteArticleStore(path=str(tmp_path / "s.db"))
    store.open({})
    connection = store._require_connection()
    with connection:
        connection.execute("INSERT INTO kb_builds (finished_at) VALUES ('t')")
        for n, place in [(1, "Germany"), (2, "Japan"), (3, "Japan")]:
            connection.execute(
                "INSERT INTO kb_citations VALUES (?, ?, 'Wire', '', ?, '', 1)",
                (f"https://ex.com/{n}", f"Story {n}", f"2026-12-1{n}T08:00:00+00:00"),
            )
            connection.executemany(
                "INSERT INTO kb_mentions VALUES (?, ?, ?, ?, 1)",
                [
                    (f"https://ex.com/{n}", "topic", "telemedicine", "Grows."),
                    (f"https://ex.com/{n}", "place", place, "There."),
                ],
            )
    with patch.object(asking, "create_llm", return_value=Writer()):
        result = asking.ask(store, {}, "How is telemedicine doing?")
    searched = asking.search(store, {}, "How is telemedicine doing?", plan=result.plan)
    store.close()

    text = asking.render_text(result)
    assert "Based on 3 articles read 2026-12-11 to 2026-12-13: Europe 1, Asia-Pacific 2." in text
    assert [d.citation.link for d in searched] == [d.citation.link for d in result.selected]

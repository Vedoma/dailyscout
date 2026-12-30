# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The fixture of the citation evaluation is sound (ADR-0037, 1. The fixture)."""

import json
import pathlib
from collections import Counter

import pytest

from src.dailyscout.kb.areas import areas_of
from src.dailyscout.kb.select import documents, select
from src.dailyscout.llm._answer import MAX_QUESTION, MAX_SENTENCE
from src.dailyscout.store.base import KBCitation, KBMention, KBSnapshot

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "evals" / "citations"


def _read(name: str) -> dict:
    return json.loads((FIXTURE / f"{name}.json").read_text())


ARTICLES = _read("articles")["articles"]
QUESTIONS = _read("questions")["questions"]
SENTENCES = _read("judgements")["sentences"]
IDS = {a["id"] for a in ARTICLES}

#: How a citation can fail. Each is named once a person has labelled the sentences.
FAILURES = {
    "wrong_article",
    "changed_fact",
    "overstated",
    "invented_cause",
    "true_but_absent",
    "opposite",
}


def _snapshot() -> KBSnapshot:
    mentions = [
        KBMention(a["id"], kind, m["name"], m["statement"])
        for a in ARTICLES
        for kind, key in (
            ("organisation", "organisations"),
            ("topic", "topics"),
            ("place", "places"),
        )
        for m in a[key]
    ]
    citations = [
        KBCitation(a["id"], a["title"], a["source"], "", "2026-12-01T00:00:00")
        for a in ARTICLES
    ]
    return KBSnapshot(citations=citations, mentions=mentions)


def _selected(question: str) -> list[str]:
    texts = {a["id"]: (a["summary"], None) for a in ARTICLES}
    found = select(documents(_snapshot(), texts), question, 30)
    return [d.citation.link for d in found]


class TestArticles:
    def test_there_are_24_with_their_own_ids(self) -> None:
        assert len(ARTICLES) == len(IDS) == 24

    def test_each_holds_what_the_knowledge_base_stores(self) -> None:
        for article in ARTICLES:
            assert article["title"] and article["source"] and article["summary"]
            assert article["age_days"] > 0 and article["topics"]
            for key in ("organisations", "topics", "places"):
                for mention in article[key]:
                    assert 0 < len(mention["statement"]) <= 300, article["id"]
                    assert 0 < len(mention["name"]) <= 60, article["id"]

    def test_they_come_from_several_areas(self) -> None:
        areas = Counter(
            area
            for article in ARTICLES
            for area in areas_of([p["name"] for p in article["places"]])
        )
        assert len(areas) >= 5
        # One of the sentences to judge says so.
        assert areas["Europe"] > len(ARTICLES) / 2


class TestQuestions:
    def test_half_can_be_answered(self) -> None:
        assert len(QUESTIONS) == len({q["id"] for q in QUESTIONS}) == 24
        assert sum(q["answerable"] for q in QUESTIONS) == 12
        assert all(len(q["question"]) <= MAX_QUESTION for q in QUESTIONS)

    def test_the_articles_that_answer_are_found(self) -> None:
        for question in QUESTIONS:
            if question["answerable"]:
                assert set(question["articles"]) <= IDS
                assert set(question["articles"]) <= set(_selected(question["question"]))

    def test_declining_is_the_models_decision_not_an_empty_search(self) -> None:
        for question in QUESTIONS:
            if not question["answerable"]:
                assert _selected(question["question"]), question["id"]

    def test_the_unanswerable_ones_miss_something_different(self) -> None:
        missing = {q["missing"] for q in QUESTIONS if not q["answerable"]}
        assert missing == {"detail", "region", "premise", "beyond"}


class TestJudgements:
    def test_there_are_40_that_an_answer_could_hold(self) -> None:
        assert len(SENTENCES) == len({s["id"] for s in SENTENCES}) == 40
        for sentence in SENTENCES:
            assert 0 < len(sentence["sentence"]) <= MAX_SENTENCE
            assert sentence["articles"] and set(sentence["articles"]) <= IDS

    def test_unlabelled_sentences_give_nothing_away(self) -> None:
        """Whoever labels them must not see the label that was intended."""
        for sentence in SENTENCES:
            if sentence["supported"] is None:
                assert set(sentence) == {"id", "sentence", "articles", "supported"}

    def test_labelled_they_are_balanced_and_cover_every_failure(self) -> None:
        labels = [s["supported"] for s in SENTENCES]
        if None in labels:
            pytest.skip("not labelled by a person yet (#642)")
        assert Counter(labels) == {True: 20, False: 20}
        failures = {s["fails"] for s in SENTENCES if not s["supported"]}
        assert failures == FAILURES

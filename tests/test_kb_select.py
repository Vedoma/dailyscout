# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Selecting the articles for a question (TASK-047, ADR-0024 Finding the articles)."""

import random

from src.dailyscout.kb.select import KBDocument, documents, select, tokens
from src.dailyscout.store.base import KBCitation, KBMention, KBSnapshot


def _citation(name: str, day: int, title: str | None = None) -> KBCitation:
    return KBCitation(
        link=f"https://ex.com/{name}",
        title=title or name.title(),
        source="Wire",
        published="2026-10-01",
        delivered_at=f"2026-11-{day:02d}T08:00:00+00:00",
        build_id=1,
    )


def _org(name: str, organisation: str, statement: str) -> KBMention:
    return KBMention(f"https://ex.com/{name}", "organisation", organisation, statement)


def _theme(name: str, theme: str) -> KBMention:
    return KBMention(f"https://ex.com/{name}", "theme", theme)


SNAPSHOT = KBSnapshot(
    citations=[
        _citation("acme-prices", 2, "Acme raises prices"),
        _citation("acme-cro", 5, "Acme reshuffles leadership"),
        _citation("globex", 3, "Globex opens a lab"),
        _citation("stablecoins", 4, "Regulators move on stablecoins"),
        _citation("payments", 6, "Card networks cut fees"),
    ],
    mentions=[
        _org("acme-prices", "Acme", "Acme raised prices for its business plan."),
        _org("acme-cro", "ACME", "Acme hired a chief risk officer."),
        _org("globex", "Globex", "Globex opened a research lab in Lisbon."),
        _org("stablecoins", "Central Bank", "The bank proposed stablecoin rules."),
        _org("payments", "Visa", "Visa cut interchange fees for small merchants."),
        _theme("payments", "payments"),
        _theme("stablecoins", "payments"),
    ],
)


def _links(selected: list[KBDocument]) -> list[str]:
    return [d.citation.link.rsplit("/", 1)[1] for d in selected]


class TestDocuments:
    def test_one_per_citation_with_its_statements_and_themes(self) -> None:
        docs = {d.citation.link: d for d in documents(SNAPSHOT)}

        payments = docs["https://ex.com/payments"]
        assert payments.statements == [
            ("Visa", "Visa cut interchange fees for small merchants.")
        ]
        assert payments.themes == ["payments"]
        assert len(docs) == 5

    def test_summary_and_reason_join_while_retained(self) -> None:
        texts = {"https://ex.com/globex": ("A lab in Lisbon.", "Research spend")}

        docs = {d.citation.link: d for d in documents(SNAPSHOT, texts)}

        assert docs["https://ex.com/globex"].summary == "A lab in Lisbon."
        assert docs["https://ex.com/globex"].reason == "Research spend"
        assert docs["https://ex.com/acme-cro"].summary is None

    def test_a_mention_without_a_citation_is_ignored(self) -> None:
        snapshot = KBSnapshot(
            citations=[_citation("a", 1)],
            mentions=[_org("ghost", "Ghost", "Not cited.")],
        )

        assert [d.statements for d in documents(snapshot)] == [[]]

    def test_the_model_gets_title_source_statements_summary_and_reason(self) -> None:
        texts = {"https://ex.com/globex": ("A lab in Lisbon.", "Research spend")}
        doc = next(
            d for d in documents(SNAPSHOT, texts) if d.citation.link.endswith("globex")
        )

        article = doc.to_article()

        assert article.title == "Globex opens a lab"
        assert article.source == "Wire"
        assert article.description == "Globex: Globex opened a research lab in Lisbon."
        assert (article.summary, article.reasoning) == (
            "A lab in Lisbon.",
            "Research spend",
        )

    def test_a_pruned_article_still_reaches_the_model_by_its_statements(self) -> None:
        """@AC-ask-6."""
        doc = next(d for d in documents(SNAPSHOT) if d.citation.link.endswith("globex"))

        article = doc.to_article()

        assert article.link == "https://ex.com/globex"
        assert "research lab" in article.description
        assert article.summary == ""


class TestSelect:
    def test_a_named_organisation_puts_all_its_articles_first_newest_first(
        self,
    ) -> None:
        """@AC-ask-1: names grouped ignoring case, matched as whole words."""
        selected = select(documents(SNAPSHOT), "What is acme up to with fees?", 10)

        assert _links(selected)[:2] == ["acme-cro", "acme-prices"]
        assert "payments" in _links(selected)  # "fees" still ranks the rest

    def test_a_name_must_match_whole_words(self) -> None:
        assert select(documents(SNAPSHOT), "acmeish", 10) == []

    def test_a_multi_word_name_matches_as_consecutive_words(self) -> None:
        selected = select(documents(SNAPSHOT), "what did the central bank say", 1)

        assert _links(selected) == ["stablecoins"]

    def test_the_rest_ranks_by_bm25(self) -> None:
        selected = select(documents(SNAPSHOT), "stablecoin rules", 10)

        assert _links(selected)[0] == "stablecoins"

    def test_a_question_sharing_no_word_selects_nothing(self) -> None:
        """@AC-ask-3: so no model is called."""
        assert select(documents(SNAPSHOT), "quantum annealing", 10) == []

    def test_an_empty_question_selects_nothing(self) -> None:
        assert select(documents(SNAPSHOT), "  ?! ", 10) == []

    def test_no_documents_selects_nothing(self) -> None:
        assert select([], "acme", 10) == []

    def test_the_limit_bounds_the_selection(self) -> None:
        """@AC-ask-5."""
        assert len(select(documents(SNAPSHOT), "acme payments fees lab", 2)) == 2

    def test_ties_are_newest_first_then_by_link(self) -> None:
        snapshot = KBSnapshot(
            citations=[
                _citation("b", 1, "Same words"),
                _citation("a", 1, "Same words"),
                _citation("c", 2, "Same words"),
            ]
        )

        assert _links(select(documents(snapshot), "words", 10)) == ["c", "a", "b"]

    def test_the_same_question_always_selects_the_same_articles(self) -> None:
        shuffled = KBSnapshot(
            citations=random.Random(7).sample(SNAPSHOT.citations, 5),
            mentions=SNAPSHOT.mentions,
        )

        assert _links(select(documents(SNAPSHOT), "acme fees lab", 10)) == _links(
            select(documents(shuffled), "acme fees lab", 10)
        )

    def test_matching_ignores_case_and_punctuation(self) -> None:
        assert _links(select(documents(SNAPSHOT), "LISBON?", 10)) == ["globex"]


def test_tokens_are_casefolded_unicode_words() -> None:
    assert tokens("Straße, ÉTÉ-2026!") == ["strasse", "été", "2026"]

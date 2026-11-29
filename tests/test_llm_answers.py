# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The model's answers are validated before they are applied (ADR-0019, #251).

@AC-untrusted-2, @AC-untrusted-3.
"""

import logging

import pytest

from src.dailyscout.llm._shared import apply_scores_to_batch, apply_summaries
from tests.conftest import make_article


def _batch(n=3):
    # Fresh from a source: not yet scored, categorised or summarised.
    return [
        make_article(
            title=f"A{i}",
            link=f"https://x.test/{i}",
            relevance_score=0,
            category=None,
            summary=None,
        )
        for i in range(n)
    ]


def _score(number, score=8, category="Tech", reasoning="why"):
    return {
        "article_number": number,
        "score": score,
        "category": category,
        "reasoning": reasoning,
    }


class TestScores:
    def test_valid_answers_apply_as_before(self):
        batch = _batch()
        passed = apply_scores_to_batch(batch, [_score(1), _score(3, score=2)], 5)
        assert passed == [batch[0]]
        assert (batch[2].relevance_score, batch[2].reasoning) == (2, "why")

    @pytest.mark.parametrize("number", [0, -1, -99, 4, 1.5, "1", True, None])
    def test_a_number_naming_no_article_is_ignored(self, number, caplog):
        batch = _batch()
        with caplog.at_level(logging.WARNING):
            passed = apply_scores_to_batch(batch, [_score(number), _score(2)], 5)
        # article 0 used to write onto the last article; nothing but #2 changes
        assert passed == [batch[1]]
        assert batch[2].relevance_score == 0 and batch[2].category is None
        assert "no such article" in caplog.text

    def test_an_integral_float_counts_as_its_number(self):
        batch = _batch()
        assert apply_scores_to_batch(batch, [_score(2.0)], 5) == [batch[1]]

    def test_a_repeated_number_is_ignored_and_the_first_answer_wins(self, caplog):
        batch = _batch()
        with caplog.at_level(logging.WARNING):
            passed = apply_scores_to_batch(
                batch, [_score(1, score=6), _score(1, score=9)], 5
            )
        assert passed == [batch[0]]
        assert batch[0].relevance_score == 6
        assert "already scored" in caplog.text

    @pytest.mark.parametrize("score", [11, -1, 99, "9", None, True, float("nan")])
    def test_a_score_off_the_scale_leaves_the_article_out(self, score):
        batch = _batch()
        passed = apply_scores_to_batch(batch, [_score(1, score=score), _score(2)], 5)
        assert passed == [batch[1]]
        assert batch[0].relevance_score == 0

    def test_a_fractional_score_is_rounded(self):
        batch = _batch()
        apply_scores_to_batch(batch, [_score(1, score=7.6)], 5)
        assert batch[0].relevance_score == 8

    def test_a_malformed_entry_does_not_cost_the_batch(self):
        batch = _batch()
        results = ["junk", {"score": 9}, _score(1, category=None), _score(3)]
        assert apply_scores_to_batch(batch, results, 5) == [batch[2]]

    def test_a_reason_that_is_not_text_is_dropped(self):
        batch = _batch()
        apply_scores_to_batch(batch, [_score(1, reasoning={"x": 1})], 5)
        assert batch[0].reasoning is None and batch[0].relevance_score == 8


class TestSummaries:
    def test_out_of_range_and_repeated_numbers_are_ignored(self, caplog):
        articles = _batch()
        with caplog.at_level(logging.WARNING):
            apply_summaries(
                articles,
                [
                    {"article_number": 0, "summary": "forged"},
                    {"article_number": 2, "summary": "real"},
                    {"article_number": 2, "summary": "overwrite"},
                ],
            )
        assert [a.summary for a in articles] == [None, "real", None]
        assert "already summarised" in caplog.text

    @pytest.mark.parametrize("summary", [None, "", "   ", 5, ["x"]])
    def test_a_summary_that_is_not_text_is_ignored(self, summary):
        articles = _batch(1)
        apply_summaries(articles, [{"article_number": 1, "summary": summary}])
        assert articles[0].summary is None

    def test_the_log_line_is_one_short_line(self, caplog):
        articles = _batch(1)
        with caplog.at_level(logging.WARNING):
            apply_summaries(articles, [{"article_number": 9, "summary": "a\nb" * 500}])
        (record,) = caplog.records
        assert "\n" not in record.getMessage()
        assert len(record.getMessage()) < 300

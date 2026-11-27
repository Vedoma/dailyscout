# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for src/dailyscout/llm/_shared.py — prompt builders."""

from src.dailyscout.llm._shared import (
    FILTER_SYSTEM,
    SUMMARIZE_SYSTEM,
    build_filter_system,
    build_summarize_system,
)


class TestBuildFilterSystem:
    def test_returns_default_when_no_user_context(self):
        assert build_filter_system({}) == FILTER_SYSTEM

    def test_returns_default_when_user_context_missing(self):
        assert build_filter_system({"top_n_stories": 10}) == FILTER_SYSTEM

    def test_returns_custom_prompt_with_user_context(self):
        config = {
            "user_context": {
                "industry": "fintech",
                "region": "Southeast Asia",
                "focus": "regulatory changes, new entrants",
            }
        }
        result = build_filter_system(config)
        assert "fintech" in result
        assert "Southeast Asia" in result
        assert "regulatory changes, new entrants" in result
        assert result != FILTER_SYSTEM

    def test_missing_fields_are_omitted_not_invented(self):
        """ADR-0013: a missing region or focus is left out, not assumed.

        This test used to assert the opposite - that a missing region became
        "global" and a missing focus "market shifts" - pinning assumptions the
        reader never made.
        """
        result = build_filter_system({"user_context": {"industry": "robotics"}})
        assert "robotics" in result
        assert "global" not in result
        assert "market shifts" not in result

    def test_empty_user_context_dict_returns_default(self):
        assert build_filter_system({"user_context": {}}) == FILTER_SYSTEM


class TestBuildSummarizeSystem:
    def test_returns_default_when_no_user_context(self):
        assert build_summarize_system({}) == SUMMARIZE_SYSTEM

    def test_returns_default_when_user_context_missing(self):
        assert build_summarize_system({"model": "gpt-4o"}) == SUMMARIZE_SYSTEM

    def test_returns_custom_prompt_with_user_context(self):
        config = {"user_context": {"industry": "climate tech"}}
        result = build_summarize_system(config)
        assert "climate tech" in result
        assert result != SUMMARIZE_SYSTEM

    def test_missing_role_and_sector_are_not_invented(self):
        """This used to assert an assumed industry of "tech" when none was given."""
        result = build_summarize_system({"user_context": {"region": "APAC"}})
        assert "tech professionals" not in result
        assert "the reader described to you" in result

    def test_empty_user_context_dict_returns_default(self):
        assert build_summarize_system({"user_context": {}}) == SUMMARIZE_SYSTEM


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


PROFILE = {
    "role": "Head of product at a 40-person B2B fintech",
    "sector": "European fintech",
    "region": "EMEA",
    "interests": ["open banking regulation", "embedded finance"],
    "ignore": ["crypto price speculation"],
    "watch": ["Revolut", "Adyen"],
}


class TestNeutralDefault:
    """@AC-context-4 — without a description, no country, region or industry is assumed."""

    def test_default_filter_prompt_assumes_no_audience(self):
        for term in ("Polish", "Europe", "US-only", "gaming", "fintech", "SaaS"):
            assert term not in FILTER_SYSTEM, f"default prompt assumes {term!r}"

    def test_default_summarize_prompt_assumes_no_audience(self):
        assert "European" not in SUMMARIZE_SYSTEM

    def test_unconfigured_config_gets_the_neutral_default(self):
        assert build_filter_system({}) == FILTER_SYSTEM


class TestProfilePrompts:
    def test_every_profile_field_reaches_the_filter_prompt(self):
        """@AC-context-1."""
        result = build_filter_system({"profile": PROFILE})
        for value in ("Head of product", "European fintech", "EMEA",
                      "open banking regulation", "embedded finance"):
            assert value in result

    def test_ignore_becomes_an_instruction(self):
        """@AC-context-2."""
        result = build_filter_system({"profile": PROFILE})
        assert "not relevant to this reader" in result
        assert "crypto price speculation" in result

    def test_watch_becomes_an_instruction(self):
        """@AC-context-3."""
        result = build_filter_system({"profile": PROFILE})
        assert "Watch list" in result
        assert "Revolut; Adyen" in result

    def test_reasoning_is_asked_to_explain_relevance_to_this_reader(self):
        """Feeds @AC-context-7: the stored reason is about this reader."""
        assert "matter to this reader" in build_filter_system({"profile": PROFILE})

    def test_absent_ignore_and_watch_add_no_empty_instructions(self):
        result = build_filter_system({"profile": {"sector": "fintech"}})
        assert "Watch list" not in result
        assert "(category Skip)" not in result

    def test_summaries_are_framed_for_the_role(self):
        result = build_summarize_system({"profile": PROFILE})
        assert "Head of product at a 40-person B2B fintech" in result
        assert "matter to this reader" in result

    def test_summaries_fall_back_to_the_sector(self):
        result = build_summarize_system({"profile": {"sector": "climate tech"}})
        assert "a professional in climate tech" in result

    def test_prompt_is_deterministic(self):
        assert build_filter_system({"profile": PROFILE}) == build_filter_system({"profile": PROFILE})

    def test_user_context_still_shapes_the_prompt(self):
        """@AC-context-5 end to end: the legacy key still reaches the model."""
        result = build_filter_system({"user_context": {"industry": "AR hardware", "focus": "patents"}})
        assert "AR hardware" in result and "patents" in result

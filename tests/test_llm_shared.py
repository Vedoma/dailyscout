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

    def test_custom_prompt_uses_defaults_for_missing_keys(self):
        config = {"user_context": {"industry": "robotics"}}
        result = build_filter_system(config)
        assert "robotics" in result
        assert "global" in result  # default region
        assert "market shifts" in result  # default focus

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

    def test_custom_prompt_uses_default_industry_when_missing(self):
        config = {"user_context": {"region": "APAC"}}
        result = build_summarize_system(config)
        assert "tech" in result  # default industry

    def test_empty_user_context_dict_returns_default(self):
        assert build_summarize_system({"user_context": {}}) == SUMMARIZE_SYSTEM

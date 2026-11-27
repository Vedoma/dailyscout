# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for reader profile resolution (ADR-0013, TASK-021)."""

from src.dailyscout.profile import resolve_profile


class TestProfile:
    def test_profile_is_returned_cleaned(self) -> None:
        profile, warnings = resolve_profile(
            {"profile": {"role": " CTO ", "watch": ["Adyen", " "], "ignore": []}}
        )
        assert profile == {"role": "CTO", "watch": ["Adyen"]}
        assert warnings == []

    def test_a_profile_of_blanks_is_treated_as_absent(self) -> None:
        assert resolve_profile({"profile": {"role": " ", "interests": []}}) == (None, [])

    def test_no_profile_and_no_user_context(self) -> None:
        assert resolve_profile({}) == (None, [])


class TestUserContextMapping:
    """@AC-context-5 — an existing configuration keeps working."""

    def test_user_context_maps_onto_a_profile(self) -> None:
        profile, _ = resolve_profile(
            {
                "user_context": {
                    "industry": "augmented reality hardware",
                    "region": "Europe",
                    "focus": "competitor moves, supply chain shifts, ,patent filings",
                }
            }
        )
        assert profile == {
            "sector": "augmented reality hardware",
            "region": "Europe",
            "interests": ["competitor moves", "supply chain shifts", "patent filings"],
        }

    def test_mapping_warns_and_names_the_replacement(self) -> None:
        _, warnings = resolve_profile({"user_context": {"industry": "fintech"}})
        assert len(warnings) == 1
        assert "deprecated" in warnings[0] and "'profile'" in warnings[0]

    def test_profile_wins_when_both_are_set(self) -> None:
        profile, warnings = resolve_profile(
            {"profile": {"sector": "fintech"}, "user_context": {"industry": "gaming"}}
        )
        assert profile == {"sector": "fintech"}
        assert len(warnings) == 1 and "ignored" in warnings[0]

    def test_empty_user_context_is_not_a_profile(self) -> None:
        profile, _ = resolve_profile({"user_context": {"focus": " , "}})
        assert profile is None


class TestPurity:
    def test_resolution_logs_nothing(self, caplog) -> None:
        """The prompt builders resolve twice per run; logging here would double every warning."""
        resolve_profile({"user_context": {"industry": "fintech"}})
        assert caplog.records == []

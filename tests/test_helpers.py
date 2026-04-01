# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for src/dailyscout/helpers.py."""

import pytest

from src.dailyscout.helpers import _call_with_retry, strip_html


class TestStripHtml:
    def test_removes_tags(self):
        assert strip_html("<p>Hello <b>world</b></p>") == "Hello world"

    def test_decodes_entities(self):
        assert strip_html("Rock &amp; Roll") == "Rock & Roll"

    def test_empty_string(self):
        assert strip_html("") == ""

    def test_none_passthrough(self):
        # strip_html guards against falsy input
        assert strip_html(None) is None  # type: ignore[arg-type]

    def test_plain_text_unchanged(self):
        assert strip_html("No HTML here") == "No HTML here"

    def test_strips_whitespace(self):
        assert strip_html("  <span>  hi  </span>  ") == "hi"


class TestCallWithRetry:
    def test_success_first_attempt(self):
        result = _call_with_retry(lambda: 42)
        assert result == 42

    def test_retries_on_exception(self):
        calls = []

        def flaky():
            calls.append(1)
            if len(calls) < 3:
                raise ValueError("not yet")
            return "ok"

        result = _call_with_retry(flaky, max_attempts=3, base_delay=0)
        assert result == "ok"
        assert len(calls) == 3

    def test_raises_after_max_attempts(self):
        def always_fails():
            raise RuntimeError("boom")

        with pytest.raises(RuntimeError, match="boom"):
            _call_with_retry(always_fails, max_attempts=2, base_delay=0)

    def test_returns_none_when_fn_returns_none(self):
        assert _call_with_retry(lambda: None) is None

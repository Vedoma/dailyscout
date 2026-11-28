# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for src/dailyscout/helpers.py."""

import threading

import pytest

from src.dailyscout.helpers import _call_with_retry, run_with_deadline, strip_html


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


class TestRunWithDeadline:
    def test_returns_the_result(self):
        assert run_with_deadline(lambda: 42, 1, "quick") == 42

    def test_reraises_the_callers_exception_unchanged(self):
        def boom():
            raise ValueError("bad")

        with pytest.raises(ValueError, match="bad"):
            run_with_deadline(boom, 1, "boom")

    def test_a_call_past_the_deadline_times_out_on_a_daemon_thread(self):
        release = threading.Event()
        try:
            with pytest.raises(TimeoutError, match="0.05s"):
                run_with_deadline(lambda: release.wait(5), 0.05, "stalled call")
            worker = next(t for t in threading.enumerate() if t.name == "stalled call")
            assert worker.daemon
        finally:
            release.set()

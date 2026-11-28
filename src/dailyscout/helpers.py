# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Shared utility helpers for Daily Scout."""

import html
import logging
import threading
import time
from html.parser import HTMLParser
from typing import Any, Callable, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


class _HTMLStripper(HTMLParser):
    """Lightweight HTML-to-text converter.

    Collects text nodes from an HTML fragment, discarding all tags.
    """

    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self._parts.append(data)

    def get_text(self) -> str:
        """Return the concatenated plain text."""
        return "".join(self._parts)


def strip_html(text: str) -> str:
    """Remove HTML tags and decode entities from a string.

    Args:
        text: Raw string that may contain HTML markup and entities.

    Returns:
        Plain text with tags stripped and entities decoded.  Returns the
        original value unchanged if *text* is empty or falsy.
    """
    if not text:
        return text
    stripper = _HTMLStripper()
    stripper.feed(html.unescape(text))
    return stripper.get_text().strip()


def _call_with_retry(
    fn: Callable[[], Any],
    max_attempts: int = 3,
    base_delay: float = 2.0,
) -> Any:
    """Call *fn*, retrying on exception with exponential backoff.

    Args:
        fn: Zero-argument callable to invoke.
        max_attempts: Total number of tries before re-raising the exception.
        base_delay: Initial delay in seconds; doubled after each failure.

    Returns:
        The return value of *fn* on the first successful call.

    Raises:
        Exception: Re-raises the last exception if all attempts fail.
    """
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except Exception as exc:
            if attempt == max_attempts:
                raise
            delay = base_delay * (2 ** (attempt - 1))
            logger.warning(
                "Attempt %d/%d failed (%s). Retrying in %.1fs…",
                attempt,
                max_attempts,
                exc,
                delay,
            )
            time.sleep(delay)


def run_with_deadline(fn: Callable[[], T], seconds: float, name: str) -> T:
    """Call *fn* on a worker thread and give up on it after *seconds*.

    A per-socket timeout does not bound a whole request: a server sending a
    byte every few seconds never trips it, and name resolution is not covered
    at all. Running the call on a daemon thread and abandoning it at a deadline
    does, without keeping the process alive if the call never returns.

    Args:
        fn: Zero-argument callable to invoke.
        seconds: Longest the call may take in total.
        name: The worker thread's name, for logs and debugging.

    Returns:
        Whatever *fn* returned.

    Raises:
        TimeoutError: *fn* had not returned within *seconds*.
        Exception: Whatever *fn* raised, unchanged.
    """
    results: list[T] = []
    errors: list[Exception] = []

    def call() -> None:
        try:
            results.append(fn())
        except Exception as exc:  # re-raised on the calling thread below
            errors.append(exc)

    worker = threading.Thread(target=call, name=name, daemon=True)
    worker.start()
    worker.join(seconds)
    if worker.is_alive():
        raise TimeoutError(f"no complete response within {seconds}s")
    if errors:
        raise errors[0]
    return results[0]

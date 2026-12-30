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


class TolerantHTMLParser(HTMLParser):
    """An HTML parser that no markup can stop.

    Python's own raised ``AssertionError`` for a declaration it does not know, such
    as ``<![x[``, until 3.11.14, 3.12.12 and 3.13.4; Ubuntu 24.04 ships 3.12.3.
    One item of a feed then cost the rest of it (#653). Such a
    declaration is skipped up to its ``>``, as browsers and newer versions do.
    """

    def parse_marked_section(self, i: int, report: bool = True) -> int:
        try:
            return super().parse_marked_section(i, report)
        except AssertionError:
            return self.parse_bogus_comment(i)


class _HTMLStripper(TolerantHTMLParser):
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


#: Tags that end a line of text when HTML becomes plain text.
_BLOCK_TAGS = frozenset(
    "address article aside blockquote br dd div dl dt figcaption figure footer "
    "h1 h2 h3 h4 h5 h6 header hr li main nav ol p pre section table tr ul".split()
)

#: Tags whose content is never text.
_SKIPPED_TAGS = frozenset({"script", "style", "template", "noscript"})


class _TextExtractor(TolerantHTMLParser):
    """HTML to plain text that keeps paragraphs apart (ADR-0027)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._skipping = 0

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in _SKIPPED_TAGS:
            self._skipping += 1
        elif tag in _BLOCK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIPPED_TAGS:
            self._skipping = max(0, self._skipping - 1)
        elif tag in _BLOCK_TAGS:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skipping:
            self._parts.append(data)

    def get_text(self) -> str:
        lines = (" ".join(line.split()) for line in "".join(self._parts).split("\n"))
        paragraphs: list[str] = []
        for line in lines:
            if line:
                paragraphs.append(line)
            elif paragraphs and paragraphs[-1]:
                paragraphs.append("")
        return "\n".join(paragraphs).strip()


def html_to_text(text: str | None) -> str:
    """*text*, an HTML fragment, as plain text with one line per block.

    Unlike :func:`strip_html`, block elements (paragraphs, list items,
    headings) end a line, runs of whitespace collapse, and script and style
    content is dropped, so a post's text stays readable once stored.
    """
    if not text:
        return ""
    extractor = _TextExtractor()
    extractor.feed(text)
    extractor.close()
    return extractor.get_text()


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


def error_name(exc: BaseException) -> str:
    """What went wrong with a request, without the address it was sent to.

    ``requests`` puts the whole URL in its messages, and a webhook's URL is the
    secret that lets anyone post to it, so the message must not be logged (C7).
    """
    return type(exc).__name__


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

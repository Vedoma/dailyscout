"""Shared utility helpers for Daily Scout."""

import html
import logging
import time
from html.parser import HTMLParser
from typing import Any, Callable

logger = logging.getLogger(__name__)


class _HTMLStripper(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self._parts.append(data)

    def get_text(self) -> str:
        return "".join(self._parts)


def strip_html(text: str) -> str:
    """Remove HTML tags and decode entities from a string."""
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
    """Call fn(), retrying on exception with exponential backoff."""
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

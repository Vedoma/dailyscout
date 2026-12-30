# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Make untrusted text inert for each output format (ADR-0019, #252).

Titles come from feeds and pages; summaries and reasons come from a model that
read them. Neither may add a link, a mention or markup to what the reader sees,
so each renderer passes them through the function for its format. Article
links are made clickable only when :func:`is_web_link` holds.
"""

import re
import unicodedata
from urllib.parse import SplitResult, urlsplit


def split_link(link: str | None) -> SplitResult:
    """The parts of *link*, all empty when it is no address at all.

    ``urlsplit`` raises ``ValueError`` for some malformed ones, such as
    ``http://[``, and a link comes from a feed or a page: it must not be able to
    stop a digest (#652).
    """
    try:
        return urlsplit((link or "").strip())
    except ValueError:
        return SplitResult("", "", "", "", "")


def is_web_link(link: str | None) -> bool:
    """True when *link* is an ``http`` or ``https`` URL with a host."""
    parts = split_link(link)
    return parts.scheme in ("http", "https") and bool(parts.netloc)


def plain(text: str | None) -> str:
    """*text* on one line, with every control character removed (``@AC-ask-7``).

    An escape sequence from an article or the model could otherwise move the
    cursor, recolour or erase the terminal, or hide a hyperlink in it.
    """
    visible = "".join(
        " " if ch in "\t\n\r" else ch
        for ch in (text or "")
        if ch in "\t\n\r" or unicodedata.category(ch) != "Cc"
    )
    return " ".join(visible.split())


def _encode(link: str, chars: str) -> str:
    """Percent-encode each of *chars* in *link*, so it cannot end its markup."""
    return "".join(f"%{ord(c):02X}" if c in chars else c for c in link.strip())


# Slack mrkdwn. Slack documents exactly three control characters, escaped as
# entities; with them escaped, no <url|text>, <!channel> or <@U…> can form.
def slack_text(text: str | None) -> str:
    """*text* with ``&``, ``<`` and ``>`` escaped as Slack documents."""
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def slack_link(link: str) -> str:
    """*link* safe inside ``<link|text>``: ``|``, ``<``, ``>`` percent-encoded."""
    return _encode(link, "|<> ")


# Google Chat text. Its links and mentions (<url|text>, <users/all>) open with
# "<", and its documentation does not say that entities are decoded, so the
# brackets are replaced with look-alikes that no syntax uses.
def chat_text(text: str | None) -> str:
    """*text* with ``<`` and ``>`` replaced by ``‹`` and ``›``."""
    return (text or "").replace("<", "‹").replace(">", "›")


def chat_link(link: str) -> str:
    """*link* safe inside ``<link|text>``."""
    return _encode(link, "|<> ")


# CommonMark: an escaped ASCII punctuation character is literal. Only the ones
# that can open inline markup are escaped, so a report stays readable as plain
# text in a terminal: links and images ([ ] !), emphasis and code (* _ ` ~),
# HTML and autolinks (< > &), tables (|) and escapes themselves (\). Newlines
# are collapsed, and a leading block marker is escaped, so no text can start
# a heading, quote or list.
_MD_INLINE = re.compile(r"([\\`*_\[\]~|&!])")
_MD_BLOCK_START = re.compile(r"^(#|>|[-+]\s|\d+[.)]\s)")


def markdown_text(text: str | None) -> str:
    """*text* as literal Markdown: one line, no link, image, HTML or block."""
    one_line = " ".join((text or "").split())
    escaped = _MD_INLINE.sub(r"\\\1", one_line)
    escaped = escaped.replace("<", "&lt;").replace(">", "&gt;")
    return _MD_BLOCK_START.sub(r"\\\1", escaped) if escaped else escaped


def markdown_link(link: str) -> str:
    """*link* as a Markdown link destination: nothing in it can end the link."""
    return _encode(link, " ()<>\n")

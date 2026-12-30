# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Broken markup costs nothing but itself, whichever Python runs it (#653)."""

from html.parser import HTMLParser
from unittest.mock import patch

import feedparser
import pytest

from src.dailyscout.discover import discover
from src.dailyscout.helpers import html_to_text, strip_html
from src.dailyscout.sources.rss import _fetch_articles


@pytest.fixture(params=["this Python", "an older Python"], autouse=True)
def python(request, monkeypatch) -> None:
    """Also behave as Python 3.12.3 does, whatever runs the tests.

    It hands every ``<![`` to ``parse_marked_section``, which raises for one it does
    not know. Versions since 3.11.14 and 3.12.12 no longer ask it.
    """
    if request.param == "an older Python":
        newer = HTMLParser.parse_html_declaration

        def parse_html_declaration(self, i):
            if self.rawdata[i : i + 3] == "<![":
                return self.parse_marked_section(i)
            return newer(self, i)

        monkeypatch.setattr(
            HTMLParser, "parse_html_declaration", parse_html_declaration
        )


@pytest.mark.parametrize("junk", ["<![x[ y ]]>", "<![if IE]>", "<![", "<![x["])
@pytest.mark.parametrize("read", [strip_html, html_to_text])
def test_the_text_before_it_is_kept(read, junk: str) -> None:
    assert read(f"The rule applies {junk}").startswith("The rule applies")


def test_the_text_after_it_is_kept() -> None:
    assert html_to_text("<p>One <![x[ y ]]> two</p>") == "One two"


def test_the_rest_of_the_feed_is_read() -> None:
    items = "".join(
        f"<item><title>Story {n}</title><link>https://e.com/{n}</link>"
        f"<description>Text {n} {'&lt;![x[ broken' if n == 1 else ''}</description></item>"
        for n in range(4)
    )
    feed = feedparser.parse(
        f'<rss version="2.0"><channel><title>T</title>{items}</channel></rss>'.encode()
    )
    with patch("src.dailyscout.sources.rss._parse_feed", return_value=feed):
        found = _fetch_articles({"EMEA": [{"name": "F", "url": "u"}]}, 24, 10)
    assert [a.title for a in found] == [f"Story {n}" for n in range(4)]


def test_discover_still_finds_the_feeds_of_the_page() -> None:
    page = b"""<![x[ y ]]><link rel="alternate" type="application/rss+xml" href="/f">"""
    answer = (page, "text/html", "https://example.com/")
    with patch("src.dailyscout.discover._download", return_value=answer):
        assert discover("https://example.com")[0]["url"] == "https://example.com/f"

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Each feed entry's own content becomes the article's text (TASK-069, ADR-0027).

@AC-pub-1: a Substack post, or a blog that carries its posts in full, is read
with its text from the feed. Real feed documents are parsed by feedparser.
"""

from datetime import datetime, timezone
from unittest.mock import patch

import feedparser
import pytest

from src.dailyscout.article_text import add_article_text
from src.dailyscout.helpers import html_to_text
from src.dailyscout.models import NewsArticle
from src.dailyscout.sources.rss import RSSSource, _fetch_articles

NOW = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")

SUBSTACK_RSS = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/">
<channel><title>Acme Weekly</title><generator>Substack</generator>
<item>
  <title>Acme raises prices</title>
  <link>https://acmeweekly.substack.com/p/acme-raises-prices</link>
  <description>A short teaser.</description>
  <pubDate>{NOW}</pubDate>
  <content:encoded><![CDATA[<p>Acme raised <b>prices</b> by 10%.</p><script>evil()</script>
  <h2>Why</h2><ul><li>Costs rose.</li><li>Demand held.</li></ul>]]></content:encoded>
</item>
<item>
  <title>No body</title>
  <link>https://acmeweekly.substack.com/p/no-body</link>
  <description>Only a teaser.</description>
  <pubDate>{NOW}</pubDate>
</item>
</channel></rss>"""

ATOM = f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>A blog</title>
<entry><title>Post</title><link href="https://blog.example/post"/>
<updated>{datetime.now(timezone.utc).isoformat()}</updated>
<summary>Teaser</summary>
<content type="html">&lt;p&gt;First paragraph.&lt;/p&gt;&lt;p&gt;Second.&lt;/p&gt;</content>
</entry></feed>"""


def _fetch(document: str, limit: int = 4000) -> list[NewsArticle]:
    with patch("src.dailyscout.sources.rss._parse_feed", return_value=feedparser.parse(document)):
        return _fetch_articles(
            {"Global": [{"name": "Feed", "url": "https://x"}]}, 24, 20, limit
        )


class TestFeedText:
    def test_a_substack_post_keeps_its_text(self) -> None:
        """@AC-pub-1."""
        first, second = _fetch(SUBSTACK_RSS)

        assert first.text == "Acme raised prices by 10%.\n\nWhy\n\nCosts rose.\n\nDemand held."
        assert first.description == "A short teaser."
        assert second.text is None

    def test_an_atom_entry_keeps_its_text(self) -> None:
        [article] = _fetch(ATOM)

        assert article.text == "First paragraph.\n\nSecond."

    def test_text_is_capped(self) -> None:
        [first, _] = _fetch(SUBSTACK_RSS, limit=12)

        assert first.text == "Acme raised "

    def test_the_source_passes_the_configured_bound(self) -> None:
        with patch("src.dailyscout.sources.rss._fetch_articles", return_value=[]) as fetch, patch(
            "src.dailyscout.sources.rss.load_feed_sources", return_value={}
        ):
            RSSSource().fetch({"article_text_max_chars": 900})

        assert fetch.call_args.args[3] == 900

    def test_a_script_never_becomes_text(self) -> None:
        [first, _] = _fetch(SUBSTACK_RSS)

        assert "evil" not in first.text


class TestHtmlToText:
    @pytest.mark.parametrize(
        ("html", "text"),
        [
            ("<p>a</p><p>b</p>", "a\n\nb"),
            ("one<br>two", "one\ntwo"),
            ("  spaced   <i>out</i>  ", "spaced out"),
            ("&amp; &lt;tag&gt;", "& <tag>"),
            ("<style>p{}</style>kept", "kept"),
            ("", ""),
        ],
    )
    def test_conversion(self, html, text) -> None:
        assert html_to_text(html) == text


class TestPageFetching:
    def test_an_article_with_text_is_not_fetched_again(self) -> None:
        class Fetcher:
            def __init__(self) -> None:
                self.urls: list[str] = []

            def text(self, url):
                self.urls.append(url)
                return "From the page " * 30

        fetcher = Fetcher()
        with_text = NewsArticle("A", "https://a", "", "", "", "", text="From the feed.")
        without = NewsArticle("B", "https://b", "", "", "", "")

        add_article_text([with_text, without], {}, fetcher)

        assert fetcher.urls == ["https://b"]
        assert with_text.text == "From the feed."
        assert without.text.startswith("From the page")

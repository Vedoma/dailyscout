# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Feed items dated by their update time (TASK-108, technical-spec §2.3).

GOV.UK and canada.ca Atom feeds date items only with <updated>, and RSS 1.0
feeds only with dc:date; feedparser gives such items no publication time. They
are dated by their update time, so the hours_back window applies to them.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import feedparser

from src.dailyscout.sources.rss import _fetch_articles

NOW = datetime.now(timezone.utc)
OLD = (NOW - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
NEW = (NOW - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")

ATOM = f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>Regulator</title><id>urn:x</id>
<updated>{NEW}</updated>
<entry><title>New guidance</title><link href="https://ex.gov/new"/><id>urn:1</id>
<updated>{NEW}</updated><summary>Fresh.</summary></entry>
<entry><title>Old guidance</title><link href="https://ex.gov/old"/><id>urn:2</id>
<updated>{OLD}</updated><summary>Stale.</summary></entry>
</feed>"""

RSS1 = f"""<?xml version="1.0"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
 xmlns="http://purl.org/rss/1.0/" xmlns:dc="http://purl.org/dc/elements/1.1/">
<channel rdf:about="https://ex.org/"><title>Journal</title><link>https://ex.org/</link>
<description>j</description></channel>
<item rdf:about="https://ex.org/a"><title>Recent paper</title><link>https://ex.org/a</link>
<dc:date>{NEW}</dc:date></item>
<item rdf:about="https://ex.org/b"><title>Last month's paper</title><link>https://ex.org/b</link>
<dc:date>{OLD}</dc:date></item>
</rdf:RDF>"""

UNDATED = """<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>
<item><title>No date</title><link>https://ex.org/x</link></item></channel></rss>"""


def _fetch(xml: str) -> list:
    feed = feedparser.parse(xml)
    with patch("src.dailyscout.sources.rss._parse_feed", return_value=feed):
        return _fetch_articles({"R": [{"name": "F", "url": "https://ex.org/f"}]}, 24, 20)


def test_an_atom_item_dated_only_by_updated_keeps_to_the_window() -> None:
    assert feedparser.parse(ATOM).entries[0].get("published_parsed") is None
    articles = _fetch(ATOM)
    assert [a.title for a in articles] == ["New guidance"]
    assert articles[0].published == NEW


def test_an_rss1_item_dated_only_by_dc_date_keeps_to_the_window() -> None:
    assert [a.title for a in _fetch(RSS1)] == ["Recent paper"]


def test_an_item_with_neither_date_is_still_kept_as_undated() -> None:
    articles = _fetch(UNDATED)
    assert [(a.title, a.published) for a in articles] == [("No date", "Unknown")]

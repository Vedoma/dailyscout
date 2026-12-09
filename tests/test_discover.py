# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""`dailyscout discover URL` (TASK-076, ADR-0027; @AC-pub-8, @AC-pub-9)."""

import json
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.discover import DiscoverError, discover

BLOG = b"""<html><head><title>Acme Engineering</title>
<link rel="alternate" type="application/rss+xml" title="Acme RSS" href="/feed.xml">
<link rel="alternate" type="application/atom+xml" href="https://acme.example/atom">
<link rel="alternate" type="application/rss+xml" href="/feed.xml">
<link rel="alternate" type="text/html" href="/fr">
<link rel="stylesheet" type="application/rss+xml" href="/not-a-feed">
<link rel="alternate" type="application/rss+xml" href="javascript:alert(1)">
</head><body>Hi</body></html>"""

RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>Acme Weekly</title>
<item><title>x</title><link>https://acme.substack.com/p/x</link></item></channel></rss>"""


def _serve(body: bytes, content_type: str = "text/html; charset=utf-8", final: str | None = None):
    def download(url):
        return body, content_type, final or url

    return patch("src.dailyscout.discover._download", side_effect=download)


class TestDiscover:
    def test_a_blog_s_feeds_in_page_order(self) -> None:
        """@AC-pub-8."""
        with _serve(BLOG):
            entries = discover("https://acme.example/blog/post")

        assert entries == [
            {"name": "Acme RSS", "url": "https://acme.example/feed.xml", "description": ""},
            {"name": "Acme Engineering", "url": "https://acme.example/atom", "description": ""},
        ]

    def test_a_feed_address_is_reported_as_a_feed(self) -> None:
        with _serve(RSS, "application/rss+xml"):
            entries = discover("https://acme.substack.com/feed")

        assert entries == [{"name": "Acme Weekly", "url": "https://acme.substack.com/feed", "description": ""}]

    def test_a_youtube_channel_address_needs_no_fetch(self) -> None:
        channel = "UC" + "a" * 22
        with patch("src.dailyscout.discover._download") as download:
            [entry] = discover(f"https://www.youtube.com/channel/{channel}")

        download.assert_not_called()
        assert entry["url"] == f"https://www.youtube.com/feeds/videos.xml?channel_id={channel}"

    def test_a_page_without_a_feed_is_an_error(self) -> None:
        """@AC-pub-9."""
        with _serve(b"<html><head><title>Plain</title></head></html>"), pytest.raises(
            DiscoverError, match="announces no RSS or Atom feed"
        ):
            discover("https://plain.example/")

    def test_a_youtube_consent_page_suggests_the_channel_address(self) -> None:
        with _serve(b"<html>consent</html>", final="https://consent.youtube.com/m?x=1"), pytest.raises(
            DiscoverError, match="/channel/UC"
        ):
            discover("https://www.youtube.com/@acme")

    def test_a_redirect_to_a_youtube_consent_page_also_gets_the_hint(self) -> None:
        with _serve(b"<html>consent</html>", final="https://consent.youtube.com/m?x=1"), pytest.raises(
            DiscoverError, match="/channel/UC"
        ):
            discover("https://youtu.be/acme")

    @pytest.mark.parametrize(
        "final", ["https://notyoutube.com/", "https://youtube.com.evil.example/", "https://evilyoutube.com/x"]
    )
    def test_a_host_that_only_contains_youtube_gets_no_hint(self, final) -> None:
        """CodeQL py/incomplete-url-substring-sanitization: match the host, not a suffix."""
        with _serve(b"<html>nothing</html>", final=final), pytest.raises(DiscoverError) as excinfo:
            discover("https://acme.example/")
        assert "YouTube" not in str(excinfo.value)

    @pytest.mark.parametrize("url", ["ftp://acme.example/", "acme.example", "javascript:alert(1)"])
    def test_only_http_addresses(self, url) -> None:
        with pytest.raises(DiscoverError, match="not an http"):
            discover(url)

    def test_an_unreadable_page_is_an_error(self) -> None:
        with patch("src.dailyscout.discover._download", side_effect=OSError("refused")), pytest.raises(
            DiscoverError, match="Could not read .*refused"
        ):
            discover("https://down.example/")


class TestCommand:
    def test_it_prints_json_and_writes_nothing(self, tmp_path, monkeypatch) -> None:
        monkeypatch.chdir(tmp_path)
        with _serve(BLOG):
            result = CliRunner().invoke(cli, ["discover", "https://acme.example/"])

        assert result.exit_code == 0, result.output
        assert json.loads(result.output)[0]["url"] == "https://acme.example/feed.xml"
        assert list(tmp_path.iterdir()) == []

    def test_no_feed_exits_1(self) -> None:
        with _serve(b"<html></html>"):
            result = CliRunner().invoke(cli, ["discover", "https://plain.example/"])

        assert result.exit_code == 1
        assert "announces no RSS or Atom feed" in result.output

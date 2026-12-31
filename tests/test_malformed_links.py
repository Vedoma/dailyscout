# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""A malformed link costs the article its link, never the digest (#652)."""

from unittest.mock import patch

import pytest

from src.dailyscout.article_text import is_substack_link
from src.dailyscout.delivery.email import EmailAdapter
from src.dailyscout.delivery.googlechat import GoogleChatAdapter
from src.dailyscout.delivery.slack import SlackAdapter
from src.dailyscout.delivery.teams import TeamsAdapter
from src.dailyscout.discover import DiscoverError, discover, x_handle
from src.dailyscout.models import NewsArticle
from src.dailyscout.safe_text import is_web_link
from src.dailyscout.video import is_youtube_video

#: ``urlsplit`` raises ``ValueError`` for each of these.
MALFORMED = ["http://[", "https://[::1/x", "http://a]b/c", "http://℀.com/"]


def _article(link: str, title: str) -> NewsArticle:
    return NewsArticle(
        title, link, "", "", "Wire", "EMEA", summary="S", category="Tech", relevance_score=9
    )


@pytest.mark.parametrize("link", MALFORMED)
def test_a_malformed_link_is_no_web_link(link: str) -> None:
    assert not is_web_link(link)
    assert not is_youtube_video(link)
    assert not is_substack_link(link)
    assert x_handle(link) is None
    assert EmailAdapter._safe_href(link) == "#"


def test_a_mail_links_to_the_address_that_was_checked() -> None:
    assert EmailAdapter._safe_href("\u2028https://e.com/a ") == "https://e.com/a"


def test_a_good_link_is_still_one() -> None:
    assert is_web_link(" HTTPS://example.com/a?b=[c] ")
    assert is_web_link("https://[::1]:8080/a")
    assert not is_web_link("https:///no-host") and not is_web_link(None)


@pytest.mark.parametrize("link", MALFORMED)
@pytest.mark.parametrize(
    "render",
    [
        lambda a: SlackAdapter("https://hook.invalid").format_message(a),
        lambda a: TeamsAdapter("https://hook.invalid").format_message(a),
        lambda a: GoogleChatAdapter("https://hook.invalid").format_message(a),
        lambda a: EmailAdapter._html(a, [], [], "Title"),
    ],
    ids=["slack", "teams", "googlechat", "email"],
)
def test_the_digest_goes_out_with_the_other_links(render, link: str) -> None:
    articles = [_article(link, "Broken"), _article("https://example.com/ok", "Fine")]
    message = str(render(articles))
    assert "Broken" in message and "https://example.com/ok" in message
    assert link not in message


def _page(*hrefs: str) -> tuple[bytes, str, str]:
    links = "".join(
        f'<link rel="alternate" type="application/rss+xml" href="{h}">' for h in hrefs
    )
    return f"<html>{links}</html>".encode(), "text/html", "https://example.com/"


def test_discover_skips_a_malformed_address_on_the_page() -> None:
    page = _page("http://[", "http://", "/feed.xml")
    with patch("src.dailyscout.discover._download", return_value=page):
        assert [e["url"] for e in discover("https://example.com")] == [
            "https://example.com/feed.xml"
        ]


def test_discover_says_that_a_malformed_address_is_none() -> None:
    with pytest.raises(DiscoverError, match="is not an http"):
        discover("https://[")

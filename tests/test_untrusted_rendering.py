# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Untrusted text renders inert on every output (ADR-0019, #252).

@AC-untrusted-4, @AC-untrusted-5, @AC-untrusted-6.
"""

import json
from datetime import datetime, timezone

import pytest

from src.dailyscout.delivery.googlechat import GoogleChatAdapter
from src.dailyscout.delivery.slack import SlackAdapter
from src.dailyscout.delivery.teams import TeamsAdapter
from src.dailyscout.report.render import ReportPeriod, render_markdown
from src.dailyscout.safe_text import (
    chat_text,
    is_web_link,
    markdown_link,
    markdown_text,
    slack_link,
    slack_text,
)
from tests.conftest import make_article

HOSTILE_SLACK = "Big news <!channel> <https://evil.test|click> <@U123> & more"


def _slack_text(article) -> str:
    message = SlackAdapter("https://hooks.test").format_message([article])
    return json.dumps(message, ensure_ascii=False)


class TestHelpers:
    @pytest.mark.parametrize(
        "link, ok",
        [
            ("https://a.test/x", True),
            ("HTTP://a.test", True),
            ("javascript:alert(1)", False),
            ("data:text/html,x", False),
            ("https://", False),
            ("", False),
            (None, False),
        ],
    )
    def test_only_web_links_count(self, link, ok):
        assert is_web_link(link) is ok

    def test_slack_text_escapes_its_three_control_characters(self):
        assert slack_text("a<b>&c") == "a&lt;b&gt;&amp;c"

    def test_a_link_cannot_end_slack_link_syntax(self):
        assert slack_link("https://a.test/x|y>z") == "https://a.test/x%7Cy%3Ez"

    def test_chat_text_replaces_brackets(self):
        assert chat_text("<users/all>") == "‹users/all›"

    def test_markdown_text_stays_readable(self):
        # Ordinary punctuation is untouched, so the report reads as text.
        assert (
            markdown_text("It's 3.5x faster: see p. 2.")
            == "It's 3.5x faster: see p. 2."
        )

    @pytest.mark.parametrize(
        "text",
        [
            "[click](https://evil.test)",
            "![](https://tracker.test/p.gif)",
            "<img src=x onerror=alert(1)>",
            "<https://evil.test>",
            "**bold** _it_ `code`",
        ],
    )
    def test_markdown_text_disarms_inline_markup(self, text):
        out = markdown_text(text)
        for opener in ("[", "]", "*", "_", "`", "!"):
            assert opener not in out.replace("\\" + opener, "")
        assert "<" not in out and ">" not in out

    @pytest.mark.parametrize("text", ["# Heading", "- item", "1. item", "+ item"])
    def test_markdown_text_cannot_start_a_block(self, text):
        assert markdown_text(text).startswith("\\")

    def test_a_leading_quote_marker_becomes_an_entity(self):
        assert markdown_text("> quote") == "&gt; quote"

    def test_markdown_text_is_one_line(self):
        # Mid-line, "#" and "- " start nothing.
        assert markdown_text("a\n\n# b\n- c") == "a # b - c"

    def test_a_link_cannot_end_markdown_link_syntax(self):
        assert markdown_link("https://a.test/x) y") == "https://a.test/x%29%20y"


class TestSlack:
    def test_title_and_summary_cannot_mention_or_link(self):
        out = _slack_text(make_article(title=HOSTILE_SLACK, summary=HOSTILE_SLACK))
        assert "<!channel>" not in out
        assert "<@U123>" not in out
        assert "<https://evil.test" not in out
        assert "&lt;!channel&gt;" in out

    def test_the_article_link_is_still_live(self):
        out = _slack_text(make_article(link="https://a.test/story"))
        assert "<https://a.test/story|Read more →>" in out

    def test_a_non_web_link_is_not_rendered(self):
        out = _slack_text(make_article(link="javascript:alert(1)"))
        assert "javascript" not in out and "Read more" not in out


class TestGoogleChat:
    def _text(self, article) -> str:
        return GoogleChatAdapter("https://chat.test").format_message([article])["text"]

    def test_title_and_summary_cannot_mention_or_link(self):
        hostile = "<users/all> <https://evil.test|click>"
        out = self._text(make_article(title=hostile, summary=hostile))
        assert "<users/all>" not in out and "<https://evil.test" not in out
        assert out.count("<") == 1  # only the article's own link

    def test_a_non_web_link_leaves_the_title_unlinked(self):
        out = self._text(make_article(title="T", link="javascript:x"))
        assert "javascript" not in out and "<" not in out


class TestTeams:
    def _block(self, article) -> dict:
        card = TeamsAdapter("https://teams.test").format_message([article])
        body = card["attachments"][0]["content"]["body"]
        return next(b for b in body if b["type"] == "RichTextBlock")

    def test_untrusted_text_goes_only_into_text_runs(self):
        block = self._block(
            make_article(
                title="[x](https://evil.test)", summary="**[y](https://e.test)**"
            )
        )
        assert all(run["type"] == "TextRun" for run in block["inlines"])
        urls = [
            r["selectAction"]["url"] for r in block["inlines"] if "selectAction" in r
        ]
        assert urls == ["https://example.com/test-article"]

    def test_a_non_web_link_has_no_action(self):
        block = self._block(make_article(link="javascript:x"))
        assert not any("selectAction" in run for run in block["inlines"])


class TestReport:
    def _render(self, **fields) -> str:
        article = make_article(**fields)
        moment = datetime(2026, 11, 1, tzinfo=timezone.utc)
        return render_markdown([article], ReportPeriod(start=moment, end=moment))

    def test_title_summary_and_reason_cannot_add_markup(self):
        hostile = "![](https://tracker.test/p.gif) [x](https://evil.test)\n# Owned"
        out = self._render(title=hostile, summary=hostile, reasoning=hostile)
        unescaped = out.replace("\\[", "").replace("\\]", "").replace("\\!", "")
        assert "![](" not in unescaped and "[x](" not in unescaped
        assert "\\!\\[\\](https://tracker.test/p.gif)" in out
        assert "\n# Owned" not in out

    def test_the_article_link_is_still_a_link(self):
        out = self._render(title="Story", link="https://a.test/s")
        assert "[Story](https://a.test/s)" in out

    def test_a_non_web_link_is_not_a_link(self):
        out = self._render(title="Story", link="javascript:alert(1)")
        assert "javascript" not in out and "**Story**" in out

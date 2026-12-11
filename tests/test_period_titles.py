# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""A scheduled delivery is titled with its period (TASK-057, ADR-0025).

The digest half of @AC-schedule-3: "the digest says which period it covers".
Daily output is pinned by the existing adapter tests and snapshots.
"""

import json

import pytest

from src.dailyscout.delivery.base import DeliveryAdapter
from src.dailyscout.delivery.email import EmailAdapter
from src.dailyscout.delivery.googlechat import GoogleChatAdapter
from src.dailyscout.delivery.slack import SlackAdapter
from src.dailyscout.delivery.teams import TeamsAdapter
from src.dailyscout.models import NewsArticle

TITLE = "Weekly digest — 24–30 November 2026"


def _articles() -> list[NewsArticle]:
    return [
        NewsArticle(
            title="Story",
            link="https://ex.com/1",
            description="",
            published="",
            source="Wire",
            region="",
            relevance_score=8,
            category="Tech",
            summary="A summary.",
        )
    ]


def _email() -> EmailAdapter:
    return EmailAdapter(
        smtp_host="smtp.example.com",
        smtp_port=587,
        username="user@example.com",
        password="secret",
        from_addr="digest@example.com",
        to_addrs=["recipient@example.com"],
    )


ADAPTERS = {
    "slack": lambda: SlackAdapter(webhook_url="https://hooks.slack.com/test"),
    "teams": lambda: TeamsAdapter(webhook_url="https://teams.webhook.example/test"),
    "googlechat": lambda: GoogleChatAdapter(webhook_url="https://chat.googleapis.com/test"),
}


@pytest.mark.parametrize("name", sorted(ADAPTERS))
def test_the_title_replaces_the_daily_heading(name) -> None:
    adapter = ADAPTERS[name]()

    payload = json.dumps(adapter.format_period_message(_articles(), TITLE), ensure_ascii=False)

    assert TITLE in payload
    assert "Daily Scout digest" not in payload
    assert "https://ex.com/1" in payload


@pytest.mark.parametrize("name", sorted(ADAPTERS))
def test_the_daily_message_is_the_period_message_with_the_daily_title(name) -> None:
    adapter = ADAPTERS[name]()

    payload = json.dumps(adapter.format_message(_articles()), ensure_ascii=False)

    assert "Daily Scout digest — " in payload


def test_email_subject_and_both_bodies_carry_the_title() -> None:
    message = _email().format_period_message(_articles(), TITLE)

    assert message["Subject"] == TITLE
    plain, html_part = (part.get_payload(decode=True).decode() for part in message.get_payload())
    assert plain.splitlines()[0] == TITLE
    assert f"<h1>{TITLE}</h1>" in html_part


@pytest.mark.parametrize("name", sorted(ADAPTERS))
def test_the_daily_heading_names_daily_scout_and_the_day(name, frozen_now) -> None:
    """@AC-wording-1: no topic in the heading, the day unpadded."""
    payload = json.dumps(ADAPTERS[name]().format_message(_articles()), ensure_ascii=False)

    assert "Daily Scout digest — 1 January 2026" in payload
    assert "Tech & Business" not in payload


def test_an_emailed_daily_digest_has_the_heading_as_its_subject(frozen_now) -> None:
    """@AC-wording-1: the email subject is the daily heading."""
    message = _email().format_message(_articles())

    assert message["Subject"] == "Daily Scout digest — 1 January 2026"


def test_email_escapes_the_title_in_html() -> None:
    message = _email().format_period_message(_articles(), "A <b>&</b> title")

    html_part = message.get_payload()[1].get_payload(decode=True).decode()
    assert "<h1>A &lt;b&gt;&amp;&lt;/b&gt; title</h1>" in html_part


def test_google_chat_cannot_form_a_mention_from_the_title() -> None:
    adapter = ADAPTERS["googlechat"]()

    text = adapter.format_period_message(_articles(), "<users/all> digest")["text"]

    assert "<users/all>" not in text


def test_a_third_party_adapter_delivers_without_the_title() -> None:
    class Minimal(DeliveryAdapter):
        def format_message(self, articles):
            return {"count": len(articles)}

        def deliver(self, message):
            return True

    assert Minimal().format_period_message(_articles(), TITLE) == {"count": 1}

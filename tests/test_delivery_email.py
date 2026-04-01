# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Unit tests for EmailAdapter."""

import smtplib
from email.mime.multipart import MIMEMultipart
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.delivery.email import EmailAdapter
from src.dailyscout.models import NewsArticle


def _make_article(title: str, category: str = "Tech", score: int = 7) -> NewsArticle:
    return NewsArticle(
        title=title,
        link=f"https://example.com/{title.lower().replace(' ', '-')}",
        description=f"Description of {title}",
        published="2026-03-10",
        summary=f"Summary of {title}",
        source="TestSource",
        category=category,
        region="US/NORAM",
        relevance_score=score,
    )


@pytest.fixture()
def adapter() -> EmailAdapter:
    return EmailAdapter(
        smtp_host="smtp.example.com",
        smtp_port=587,
        username="user@example.com",
        password="secret",
        from_addr="digest@example.com",
        to_addrs=["recipient@example.com"],
    )


class TestFormatMessage:
    def test_returns_mime_multipart(self, adapter: EmailAdapter) -> None:
        msg = adapter.format_message([_make_article("Tech Story")])
        assert isinstance(msg, MIMEMultipart)

    def test_contains_article_titles(self, adapter: EmailAdapter) -> None:
        articles = [
            _make_article("Alpha Article", category="Tech"),
            _make_article("Beta Article", category="Business"),
        ]
        msg = adapter.format_message(articles)
        # Decode each MIME part to check content (parts may be base64-encoded)
        decoded = "".join(
            part.get_payload(decode=True).decode()
            for part in msg.walk()
            if part.get_content_maintype() != "multipart"
        )
        assert "Alpha Article" in decoded
        assert "Beta Article" in decoded


class TestDeliver:
    def test_deliver_success(self, adapter: EmailAdapter) -> None:
        mock_smtp = MagicMock()
        with patch("smtplib.SMTP", return_value=mock_smtp) as mock_cls:
            mock_cls.return_value.__enter__ = lambda s: mock_smtp
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)
            result = adapter.deliver(adapter.format_message([_make_article("Story")]))
        assert result is True

    def test_deliver_failure_on_exception(self, adapter: EmailAdapter) -> None:
        with patch("smtplib.SMTP", side_effect=smtplib.SMTPException("connection failed")):
            result = adapter.deliver(adapter.format_message([_make_article("Story")]))
        assert result is False


class TestFromEnv:
    def test_from_env(self) -> None:
        env = {
            "EMAIL_SMTP_HOST": "smtp.test.com",
            "EMAIL_SMTP_PORT": "465",
            "EMAIL_USERNAME": "user@test.com",
            "EMAIL_PASSWORD": "pass",
            "EMAIL_FROM": "from@test.com",
            "EMAIL_TO": "a@test.com, b@test.com",
        }
        with patch.dict("os.environ", env):
            a = EmailAdapter.from_env()
        assert a._smtp_host == "smtp.test.com"
        assert a._smtp_port == 465
        assert a._to_addrs == ["a@test.com", "b@test.com"]

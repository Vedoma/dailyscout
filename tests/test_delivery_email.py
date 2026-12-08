# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Unit tests for EmailAdapter."""

import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from unittest.mock import MagicMock, patch

_Mocks = tuple[MagicMock, MagicMock, MagicMock]

import pytest

from src.dailyscout.delivery.email import (
    IMPLICIT_TLS_PORT,
    SMTP_TIMEOUT_SECONDS,
    EmailAdapter,
)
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


    def test_unexpected_category_is_rendered_under_other(
        self, adapter: EmailAdapter
    ) -> None:
        # An off-schema category, or none, used to drop the article from both
        # parts while it was still delivered and recorded.
        articles = [
            _make_article("Tech Story", category="Tech"),
            _make_article("Science Story", category="Science"),
            _make_article("Unlabelled Story", category=None),  # type: ignore[arg-type]
        ]
        msg = adapter.format_message(articles)
        plain, html_part = (
            part.get_payload(decode=True).decode()
            for part in msg.walk()
            if part.get_content_maintype() != "multipart"
        )
        assert "OTHER NEWS" in plain
        assert "Other News" in html_part
        for body in (plain, html_part):
            assert "Science Story" in body
            assert "Unlabelled Story" in body

    def test_no_other_section_when_every_category_is_known(
        self, adapter: EmailAdapter
    ) -> None:
        msg = adapter.format_message([_make_article("Tech Story")])
        decoded = "".join(
            part.get_payload(decode=True).decode()
            for part in msg.walk()
            if part.get_content_maintype() != "multipart"
        )
        assert "other news" not in decoded.lower()

class TestDeliver:
    def test_deliver_success(self, adapter: EmailAdapter) -> None:
        mock_smtp = MagicMock()
        with patch("smtplib.SMTP", return_value=mock_smtp) as mock_cls:
            mock_cls.return_value.__enter__ = lambda s: mock_smtp
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)
            result = adapter.deliver(adapter.format_message([_make_article("Story")]))
        assert result is True

    def test_deliver_failure_on_exception(self, adapter: EmailAdapter) -> None:
        with patch(
            "smtplib.SMTP", side_effect=smtplib.SMTPException("connection failed")
        ):
            result = adapter.deliver(adapter.format_message([_make_article("Story")]))
        assert result is False


class TestTransportSecurity:
    """The credentials must only ever reach a server whose certificate verified."""

    def _deliver(self, adapter: EmailAdapter) -> MagicMock:
        server = MagicMock()
        with patch("smtplib.SMTP") as smtp_cls:
            smtp_cls.return_value.__enter__.return_value = server
            assert adapter.deliver(adapter.format_message([_make_article("Story")]))
        return server

    def test_starttls_is_given_a_context(self, adapter: EmailAdapter) -> None:
        server = self._deliver(adapter)
        context = server.starttls.call_args.kwargs.get("context")
        assert isinstance(context, ssl.SSLContext)

    def test_context_requires_a_valid_certificate(self, adapter: EmailAdapter) -> None:
        context = self._deliver(adapter).starttls.call_args.kwargs["context"]
        assert context.verify_mode == ssl.CERT_REQUIRED

    def test_context_checks_the_hostname(self, adapter: EmailAdapter) -> None:
        context = self._deliver(adapter).starttls.call_args.kwargs["context"]
        assert context.check_hostname is True

    def test_tls_is_negotiated_before_login(self, adapter: EmailAdapter) -> None:
        calls = [name for name, *_ in self._deliver(adapter).method_calls]
        assert calls.index("starttls") < calls.index("login")



class TestImplicitTls:
    """Port 465 starts TLS with the connection; STARTTLS would just wait there."""

    @pytest.fixture()
    def adapter_465(self) -> EmailAdapter:
        return EmailAdapter(
            smtp_host="smtp.example.com",
            smtp_port=IMPLICIT_TLS_PORT,
            username="user@example.com",
            password="secret",
            from_addr="digest@example.com",
            to_addrs=["recipient@example.com"],
        )

    def _deliver(self, adapter: EmailAdapter) -> _Mocks:
        server = MagicMock()
        with patch("smtplib.SMTP_SSL") as ssl_cls, patch("smtplib.SMTP") as plain_cls:
            ssl_cls.return_value.__enter__.return_value = server
            assert adapter.deliver(adapter.format_message([_make_article("Story")]))
        return ssl_cls, plain_cls, server

    def test_port_465_is_assigned_to_implicit_tls(self) -> None:
        assert IMPLICIT_TLS_PORT == 465

    def test_port_465_connects_with_tls_from_the_start(
        self, adapter_465: EmailAdapter
    ) -> None:
        ssl_cls, plain_cls, _ = self._deliver(adapter_465)
        ssl_cls.assert_called_once()
        plain_cls.assert_not_called()

    def test_the_context_verifies_certificate_and_hostname(
        self, adapter_465: EmailAdapter
    ) -> None:
        ssl_cls, _, _ = self._deliver(adapter_465)
        context = ssl_cls.call_args.kwargs.get("context")
        assert isinstance(context, ssl.SSLContext)
        assert context.verify_mode == ssl.CERT_REQUIRED
        assert context.check_hostname is True

    def test_the_connection_has_a_timeout(self, adapter_465: EmailAdapter) -> None:
        ssl_cls, _, _ = self._deliver(adapter_465)
        assert ssl_cls.call_args.kwargs.get("timeout") == SMTP_TIMEOUT_SECONDS

    def test_starttls_is_not_attempted(self, adapter_465: EmailAdapter) -> None:
        _, _, server = self._deliver(adapter_465)
        server.starttls.assert_not_called()
        server.login.assert_called_once()

    def test_port_587_still_uses_starttls(self, adapter: EmailAdapter) -> None:
        ssl_cls, plain_cls, _ = self._deliver_plain(adapter)
        ssl_cls.assert_not_called()
        plain_cls.assert_called_once()

    def _deliver_plain(self, adapter: EmailAdapter) -> _Mocks:
        server = MagicMock()
        with patch("smtplib.SMTP_SSL") as ssl_cls, patch("smtplib.SMTP") as plain_cls:
            plain_cls.return_value.__enter__.return_value = server
            assert adapter.deliver(adapter.format_message([_make_article("Story")]))
        server.starttls.assert_called_once()
        return ssl_cls, plain_cls, server

class TestTimeout:
    """An unresponsive mail server must not hang the run (NFR-001)."""

    def test_connection_is_opened_with_a_timeout(self, adapter: EmailAdapter) -> None:
        with patch("smtplib.SMTP") as smtp_cls:
            adapter.deliver(adapter.format_message([_make_article("Story")]))
        assert smtp_cls.call_args.kwargs.get("timeout") == SMTP_TIMEOUT_SECONDS

    def test_the_timeout_is_bounded(self) -> None:
        assert 0 < SMTP_TIMEOUT_SECONDS <= 60

    def test_a_timed_out_send_is_a_failed_delivery(self, adapter: EmailAdapter) -> None:
        with patch("smtplib.SMTP", side_effect=TimeoutError("timed out")):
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


class TestHtmlEscaping:
    """Regression tests for #131.

    Article fields come from RSS feeds, or from LLM output derived from them —
    untrusted in both cases. The HTML part previously interpolated them raw.
    """

    @staticmethod
    def _html_part(msg: MIMEMultipart) -> str:
        html_parts = [
            p.get_payload(decode=True).decode()
            for p in msg.walk()
            if p.get_content_type() == "text/html"
        ]
        assert html_parts, "no text/html part found"
        return html_parts[0]

    def test_markup_in_title_is_escaped(self, adapter: EmailAdapter) -> None:
        article = _make_article("Normal")
        article.title = "<script>alert('xss')</script>"

        body = self._html_part(adapter.format_message([article]))

        assert "<script>" not in body
        assert "&lt;script&gt;" in body

    def test_markup_in_summary_and_source_is_escaped(
        self, adapter: EmailAdapter
    ) -> None:
        article = _make_article("Normal")
        article.summary = "<img src=x onerror=alert(1)>"
        article.source = "<b>Evil</b>"

        body = self._html_part(adapter.format_message([article]))

        assert "<img" not in body
        assert "<b>Evil</b>" not in body
        assert "&lt;img" in body

    def test_quotes_in_title_cannot_break_out_of_the_link(
        self, adapter: EmailAdapter
    ) -> None:
        article = _make_article("Normal")
        article.title = 'x"><script>alert(1)</script>'

        body = self._html_part(adapter.format_message([article]))

        assert "<script>" not in body
        assert '"><script>' not in body

    def test_javascript_url_is_not_used_as_href(self, adapter: EmailAdapter) -> None:
        article = _make_article("Normal")
        article.link = "javascript:alert(1)"

        body = self._html_part(adapter.format_message([article]))

        assert "javascript:" not in body
        assert 'href="#"' in body

    def test_ordinary_https_link_is_preserved(self, adapter: EmailAdapter) -> None:
        article = _make_article("Normal")
        article.link = "https://example.com/story?a=1&b=2"

        body = self._html_part(adapter.format_message([article]))

        # Escaped for the attribute context, but still the real destination.
        assert "https://example.com/story?a=1&amp;b=2" in body
        assert 'href="#"' not in body

    def test_plain_text_part_is_unchanged(self, adapter: EmailAdapter) -> None:
        article = _make_article("Normal")
        article.title = "Plain & Simple"

        plain = [
            p.get_payload(decode=True).decode()
            for p in adapter.format_message([article]).walk()
            if p.get_content_type() == "text/plain"
        ][0]

        # The text/plain part must NOT be HTML-escaped.
        assert "Plain & Simple" in plain
        assert "&amp;" not in plain

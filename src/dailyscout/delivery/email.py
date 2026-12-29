# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Email delivery adapter using smtplib (stdlib).

Sends digests as multipart emails with both plain-text and HTML
renderings.  Uses only stdlib modules — no extra dependencies.
"""

import html
import logging
import os
import smtplib
import ssl
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from urllib.parse import urlparse

from ..models import Briefing, NewsArticle
from ..schedule import daily_title
from ._briefing import NO_QUOTE, by_stake, one_line, statement, stories
from .base import DeliveryAdapter

logger = logging.getLogger(__name__)

#: Longest any single SMTP socket operation may block. Without it smtplib
#: falls back to the global socket default, which is no timeout at all, so
#: an unresponsive mail server could hang the run (NFR-001). Matches the
#: webhook adapters' 30 seconds.
SMTP_TIMEOUT_SECONDS = 30

#: The submission port on which TLS starts with the connection rather than
#: being negotiated by STARTTLS (RFC 8314). A server listening here never
#: speaks plaintext SMTP, so a STARTTLS client just waits for a greeting
#: that is not coming.
IMPLICIT_TLS_PORT = 465


class EmailAdapter(DeliveryAdapter):
    """Deliver digests via SMTP email with plain text and HTML parts.

    On port 465 the connection uses implicit TLS; on any other port
    (default 587) it is upgraded with STARTTLS. Either way the server's
    certificate must verify before credentials are sent.
    Construct directly or use the :meth:`from_env` classmethod to read
    credentials from environment variables.
    """

    def __init__(
        self,
        smtp_host: str,
        smtp_port: int,
        username: str,
        password: str,
        from_addr: str,
        to_addrs: list[str],
    ) -> None:
        """Initialize with SMTP connection parameters.

        Args:
            smtp_host: SMTP server hostname.
            smtp_port: SMTP server port: 465 for implicit TLS, otherwise
                STARTTLS (typically 587).
            username: SMTP authentication username.
            password: SMTP authentication password.
            from_addr: Sender email address.
            to_addrs: List of recipient email addresses.
        """
        self._smtp_host = smtp_host
        self._smtp_port = smtp_port
        self._username = username
        self._password = password
        self._from_addr = from_addr
        self._to_addrs = to_addrs

    @classmethod
    def from_env(cls) -> "EmailAdapter":
        """Build an :class:`EmailAdapter` from environment variables.

        Required:
            ``EMAIL_SMTP_HOST``, ``EMAIL_USERNAME``, ``EMAIL_PASSWORD``,
            ``EMAIL_FROM``, ``EMAIL_TO`` (comma-separated for multiple).

        Optional:
            ``EMAIL_SMTP_PORT`` (default ``587``).

        Returns:
            A configured :class:`EmailAdapter` instance.

        Raises:
            MissingCredentialError: If a required environment variable is
                missing.  Previously this raised ``KeyError``, which meant the
                email path failed differently from every other adapter.
        """
        from ..plugins import require_env

        return cls(
            smtp_host=require_env("EMAIL_SMTP_HOST", "email"),
            smtp_port=int(os.environ.get("EMAIL_SMTP_PORT", "587")),
            username=require_env("EMAIL_USERNAME", "email"),
            password=require_env("EMAIL_PASSWORD", "email"),
            from_addr=require_env("EMAIL_FROM", "email"),
            to_addrs=[a.strip() for a in require_env("EMAIL_TO", "email").split(",")],
        )

    def format_message(self, articles: list[NewsArticle]) -> MIMEMultipart:
        """Format articles as a MIMEMultipart email with text and HTML parts.

        Args:
            articles: Scored and summarized articles.

        Returns:
            A :class:`~email.mime.multipart.MIMEMultipart` ``"alternative"``
            message with plain-text and HTML renderings.
        """
        return self.format_period_message(articles, daily_title(datetime.now().date()))

    def format_period_message(
        self, articles: list[NewsArticle], title: str
    ) -> MIMEMultipart:
        """Format articles as an email whose subject and heading are *title*."""
        tech_articles = [a for a in articles if a.category == "Tech"]
        business_articles = [a for a in articles if a.category == "Business"]
        # A category the LLM invented (or none at all) still reaches the
        # reader: the article is delivered and recorded either way, so
        # dropping it here would lose it for good.
        other_articles = [a for a in articles if a.category not in ("Tech", "Business")]
        groups = (tech_articles, business_articles, other_articles)
        return self._message(
            title, self._plain_text(*groups, title), self._html(*groups, title)
        )

    def supports_briefing(self) -> bool:
        """Email shows alerts, digests with impacts and quiet notes."""
        return True

    def format_briefing(self, briefing: Briefing) -> MIMEMultipart:
        """Format *briefing* as an email with text and HTML parts (ADR-0035)."""
        title = one_line(briefing.title)
        articles = stories(briefing)
        tech = [a for a in articles if a.category == "Tech"]
        business = [a for a in articles if a.category == "Business"]
        other = [a for a in articles if a.category not in ("Tech", "Business")]
        plain = [title, "", *self._plain_impacts(briefing)]
        plain.extend(self._plain_news(tech, business, other))
        plain.extend(statement(briefing))
        body = f"<h1>{html.escape(title)}</h1>{self._html_impacts(briefing)}"
        body += self._html_news(tech, business, other)
        body += "".join(f"<p>{html.escape(p)}</p>" for p in statement(briefing))
        return self._message(
            title, "\n".join(plain), f"<html><body>{body}</body></html>"
        )

    def _message(self, subject: str, plain: str, body: str) -> MIMEMultipart:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = self._from_addr
        msg["To"] = ", ".join(self._to_addrs)
        msg.attach(MIMEText(plain, "plain"))
        msg.attach(MIMEText(body, "html"))
        return msg

    @staticmethod
    def _plain_impacts(briefing: Briefing) -> list[str]:
        lines = []
        for stake, entries in by_stake(briefing.impacts):
            lines.extend([stake, "-" * 40])
            for entry in entries:
                lines.append(f"{entry.level}: {entry.effect}")
                lines.append(f"  {entry.quote or NO_QUOTE}")
                lines.append(f"  {entry.count}")
                for report in entry.reports:
                    lines.append(f"  - {report.title}{report.where}")
                    if report.link:
                        lines.append(f"    {report.link}")
                lines.append("")
        return lines

    @staticmethod
    def _html_impacts(briefing: Briefing) -> str:
        parts = []
        for stake, entries in by_stake(briefing.impacts):
            parts.append(f"<h2>{html.escape(stake)}</h2>")
            for entry in entries:
                parts.append(
                    f"<p><strong>{entry.level}</strong> — {html.escape(entry.effect)}</p>"
                )
                parts.append(
                    f"<blockquote>{html.escape(entry.quote)}</blockquote>"
                    if entry.quote
                    else f"<p>{NO_QUOTE}</p>"
                )
                parts.append(f"<p>{entry.count}</p><ul>")
                for report in entry.reports:
                    title = html.escape(report.title)
                    if report.link:
                        href = html.escape(report.link, quote=True)
                        title = f'<a href="{href}">{title}</a>'
                    parts.append(f"<li>{title}{html.escape(report.where)}</li>")
                parts.append("</ul>")
        return "".join(parts)

    def deliver(self, message: MIMEMultipart) -> bool:
        """Send the email over implicit TLS on port 465, otherwise STARTTLS.

        Args:
            message: The MIMEMultipart payload from :meth:`format_message`.

        Returns:
            ``True`` on success, ``False`` on failure.
        """
        logger.info("Sending email digest to %s…", ", ".join(self._to_addrs))
        try:
            # An explicit verifying context. Without one, both starttls() and
            # SMTP_SSL use ssl._create_stdlib_context(), which checks neither
            # the certificate nor the hostname - the session is encrypted but
            # unauthenticated, and login() below would hand the credentials
            # to whoever answered.
            context = ssl.create_default_context()
            implicit_tls = self._smtp_port == IMPLICIT_TLS_PORT
            connection: smtplib.SMTP
            if implicit_tls:
                connection = smtplib.SMTP_SSL(
                    self._smtp_host,
                    self._smtp_port,
                    timeout=SMTP_TIMEOUT_SECONDS,
                    context=context,
                )
            else:
                connection = smtplib.SMTP(
                    self._smtp_host, self._smtp_port, timeout=SMTP_TIMEOUT_SECONDS
                )
            with connection as server:
                if not implicit_tls:
                    server.starttls(context=context)
                server.login(self._username, self._password)
                server.sendmail(self._from_addr, self._to_addrs, message.as_string())
            logger.info("Email digest sent successfully!")
            return True
        except Exception as e:
            logger.error("Error sending email digest: %s", e)
            return False

    @staticmethod
    def _plain_text(
        tech: list[NewsArticle],
        business: list[NewsArticle],
        other: list[NewsArticle],
        title: str,
    ) -> str:
        return "\n".join([title, "", *EmailAdapter._plain_news(tech, business, other)])

    @staticmethod
    def _plain_news(
        tech: list[NewsArticle],
        business: list[NewsArticle],
        other: list[NewsArticle],
    ) -> list[str]:
        lines = []
        for heading, group in (
            ("TECH NEWS", tech),
            ("BUSINESS NEWS", business),
            ("OTHER NEWS", other),
        ):
            if not group:
                continue
            lines.append(heading)
            lines.append("-" * 40)
            for a in group:
                lines.append(f"[{a.relevance_score}] {a.title}")
                lines.append(f"  {a.summary}")
                lines.append(f"  {a.link}")
                lines.append(f"  Source: {a.source}")
                lines.append("")
        return lines

    @staticmethod
    def _safe_href(link: str) -> str:
        """Return ``link`` if it is a safe http(s) URL, else ``"#"``.

        Article links come from untrusted feed content, so a ``javascript:``
        or ``data:`` URL must never reach an ``href``.
        """
        scheme = urlparse(link).scheme.lower()
        return link if scheme in ("http", "https") else "#"

    @staticmethod
    def _html(
        tech: list[NewsArticle],
        business: list[NewsArticle],
        other: list[NewsArticle],
        title: str,
    ) -> str:
        news = EmailAdapter._html_news(tech, business, other)
        return f"<html><body><h1>{html.escape(title)}</h1>{news}</body></html>"

    @staticmethod
    def _html_news(
        tech: list[NewsArticle],
        business: list[NewsArticle],
        other: list[NewsArticle],
    ) -> str:
        def row(a: NewsArticle) -> str:
            # Every interpolated value originates in feed content or in LLM
            # output derived from it; escape all of them. quote=True matters
            # for the href, which is an attribute context.
            href = html.escape(EmailAdapter._safe_href(a.link), quote=True)
            title = html.escape(a.title or "")
            summary = html.escape(a.summary or "")
            source = html.escape(a.source or "")
            return (
                f"<tr><td><strong>{a.relevance_score}</strong></td>"
                f'<td><a href="{href}">{title}</a></td>'
                f"<td>{summary}</td>"
                f"<td><em>{source}</em></td></tr>"
            )

        def section(heading: str, articles: list[NewsArticle]) -> str:
            rows = "".join(row(a) for a in articles)
            return (
                f"<h2>{heading}</h2>"
                f'<table border="0" cellpadding="6">'
                f"<tr><th>#</th><th>Title</th><th>Summary</th><th>Source</th></tr>"
                f"{rows}</table>"
            )

        body = ""
        if tech:
            body += section("🔧 Tech News", tech)
        if business:
            body += section("💼 Business News", business)
        if other:
            body += section("📰 Other News", other)
        return body

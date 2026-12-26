# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Abstract base class for delivery adapters.

All delivery platforms (Slack, Teams, Google Chat, Email) implement the
:class:`DeliveryAdapter` interface defined here.
"""

from abc import ABC, abstractmethod
from typing import Any

from ..models import Briefing, NewsArticle


class DeliveryAdapter(ABC):
    """Interface that all delivery adapters must implement.

    Concrete subclasses must provide a two-step workflow: format the digest
    into a platform-native payload, then deliver it.
    """

    @classmethod
    def from_env(cls) -> "DeliveryAdapter":
        """Construct the adapter from the environment.

        The default assumes no credentials are needed.  Adapters that require
        them override this and raise
        :class:`~dailyscout.plugins.MissingCredentialError` when one is absent,
        so the requirement lives with the adapter rather than with the pipeline
        (ADR-0010).
        """
        return cls()  # type: ignore[call-arg]

    @abstractmethod
    def format_message(self, articles: list[NewsArticle]) -> Any:
        """Format articles into a platform-specific message payload.

        Args:
            articles: Scored and summarized articles to include in the digest.

        Returns:
            A platform-specific payload (e.g. Slack Block Kit dict, Adaptive
            Card dict, MIMEMultipart email, or plain-text dict).
        """
        ...

    def format_period_message(self, articles: list[NewsArticle], title: str) -> Any:
        """Format a scheduled delivery, headed by *title* (ADR-0025).

        *title* names the period, such as ``Weekly digest — 24–30 November
        2026``. The default ignores it and returns :meth:`format_message`, so
        an adapter written before scheduled delivery still delivers, without
        the heading.
        """
        return self.format_message(articles)

    def supports_briefing(self) -> bool:
        """Whether :meth:`format_briefing` can be used (ADR-0035).

        ``False`` by default, so an adapter written before briefings is never
        asked for one: with stakes set, it is refused by name instead of
        leaving impacts out of its messages.
        """
        return False

    def format_briefing(self, briefing: Briefing) -> Any:
        """Format an alert, a digest with impacts, or a quiet note (ADR-0035).

        Called only when stakes are set. An implementation shows every impact
        with its stake, its level in words, its effect, its quote and a link to
        each of its articles, and escapes every field (ADR-0019).

        Raises:
            NotImplementedError: Unless the adapter overrides it.
        """
        raise NotImplementedError(f"{type(self).__name__} cannot format a briefing")

    @abstractmethod
    def deliver(self, message: Any) -> bool:
        """Send the formatted message to the destination platform.

        Args:
            message: The payload returned by one of the ``format_`` methods.

        Returns:
            ``True`` on success, ``False`` on failure.
        """
        ...

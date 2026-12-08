# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Abstract base class for delivery adapters.

All delivery platforms (Slack, Teams, Google Chat, Email) implement the
:class:`DeliveryAdapter` interface defined here.
"""

from abc import ABC, abstractmethod
from typing import Any

from ..models import NewsArticle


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

    @abstractmethod
    def deliver(self, message: Any) -> bool:
        """Send the formatted message to the destination platform.

        Args:
            message: The payload returned by :meth:`format_message`.

        Returns:
            ``True`` on success, ``False`` on failure.
        """
        ...

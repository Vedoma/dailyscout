"""Abstract base class for delivery adapters."""

from abc import ABC, abstractmethod
from typing import Any

from ..models import NewsArticle


class DeliveryAdapter(ABC):
    """Interface that all delivery adapters must implement."""

    @abstractmethod
    def format_message(self, articles: list[NewsArticle]) -> Any:
        """Format articles into a platform-specific message payload."""
        ...

    @abstractmethod
    def deliver(self, message: Any) -> bool:
        """Send the formatted message.

        Returns True on success, False on failure.
        """
        ...

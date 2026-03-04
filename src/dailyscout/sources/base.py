"""Abstract base class for source adapters."""

from abc import ABC, abstractmethod
from typing import Any

from ..models import NewsArticle


class SourceAdapter(ABC):
    """Interface that all source adapters must implement."""

    @abstractmethod
    def fetch(self, config: dict[str, Any]) -> list[NewsArticle]:
        """Fetch articles from this source.

        Returns a de-duplicated list of articles newer than the configured
        ``hours_back`` window.
        """
        ...

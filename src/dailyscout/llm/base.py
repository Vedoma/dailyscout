"""Abstract base class for LLM adapters."""

from abc import ABC, abstractmethod
from typing import Any

from ..models import NewsArticle


class LLMAdapter(ABC):
    """Interface that all LLM adapters must implement."""

    @abstractmethod
    def filter_and_categorize(
        self,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> list[NewsArticle]:
        """Score and categorize articles for relevance.

        Returns the top-N relevant articles sorted by descending score.
        Articles that don't meet the minimum score threshold are excluded.
        """
        ...

    @abstractmethod
    def generate_summaries(
        self,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> list[NewsArticle]:
        """Generate concise summaries for each article in-place.

        Every article in the returned list is guaranteed to have a non-empty
        ``summary`` attribute (falling back to a truncated description).
        """
        ...

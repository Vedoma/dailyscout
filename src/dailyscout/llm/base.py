# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Abstract base class for LLM adapters.

All LLM providers (Claude, OpenAI, Gemini, LiteLLM) implement the
:class:`LLMAdapter` interface defined here.
"""

from abc import ABC, abstractmethod
from typing import Any

from ..models import NewsArticle


class LLMAdapter(ABC):
    """Interface that all LLM adapters must implement.

    Concrete subclasses must provide two methods — one for scoring/filtering
    articles and one for generating summaries.  Both receive the full pipeline
    configuration so they can read model names, thresholds, and user context.
    """

    @abstractmethod
    def filter_and_categorize(
        self,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> list[NewsArticle]:
        """Score and categorize articles for relevance.

        Args:
            articles: Raw articles fetched from source adapters.
            config: Pipeline configuration dictionary.

        Returns:
            Top-N articles sorted by descending relevance score.  Articles
            that don't meet ``config["min_relevance_score"]`` or are
            categorized as ``"Skip"`` are excluded.
        """
        ...

    @abstractmethod
    def generate_summaries(
        self,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> list[NewsArticle]:
        """Generate concise summaries for each article in-place.

        Args:
            articles: Pre-filtered articles to summarize.
            config: Pipeline configuration dictionary.

        Returns:
            The same list with each article's ``summary`` attribute populated.
            Falls back to a truncated ``description`` for any article whose
            summary could not be generated.
        """
        ...

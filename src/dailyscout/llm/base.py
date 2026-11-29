# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Abstract base class for LLM adapters.

All LLM providers (Claude, OpenAI, Gemini, LiteLLM) implement the
:class:`LLMAdapter` interface defined here.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from ..models import NewsArticle


@dataclass
class ModelUsage:
    """What one model was asked to do in a run (ADR-0020).

    Attributes:
        calls: Responses received from the model.
        input_tokens: Input tokens the provider reported, summed.
        output_tokens: Output tokens the provider reported, summed.
        calls_without_counts: Responses that carried no token counts; their
            tokens are missing from the sums, never counted as zero.
    """

    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    calls_without_counts: int = 0


#: Usage per model name, as :meth:`LLMAdapter.usage` returns it.
LLMUsage = dict[str, ModelUsage]


def _count(value: Any) -> int | None:
    """*value* as a token count, or ``None`` when it is not one."""
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


class LLMAdapter(ABC):
    """Interface that all LLM adapters must implement.

    Concrete subclasses must provide two methods — one for scoring/filtering
    articles and one for generating summaries.  Both receive the full pipeline
    configuration so they can read model names, thresholds, and user context.
    """

    @classmethod
    def from_env(cls) -> "LLMAdapter":
        """Construct the adapter from the environment.

        The default assumes no credentials are needed.  Adapters that require
        one override this and raise
        :class:`~dailyscout.plugins.MissingCredentialError` when it is absent,
        so the credential requirement lives with the adapter rather than with
        the pipeline (ADR-0010).
        """
        return cls()  # type: ignore[call-arg]

    def usage(self) -> LLMUsage | None:
        """The calls and tokens this adapter has recorded, per model.

        ``None`` when nothing was recorded, which is the case for an adapter
        that never calls :meth:`_record_usage`.  The run logs this once the
        model work is over (ADR-0020).
        """
        recorded: LLMUsage | None = self.__dict__.get("_usage")
        return dict(recorded) if recorded else None

    def _record_usage(self, model: str, input_tokens: Any, output_tokens: Any) -> None:
        """Record one response from *model*, with the token counts it carried.

        For subclasses, called once per successful response.  A count the
        response did not carry (``None``, or anything not an integer) is
        recorded as missing, never as zero.
        """
        usage: LLMUsage = self.__dict__.setdefault("_usage", {})
        entry = usage.setdefault(model, ModelUsage())
        entry.calls += 1
        given_in, given_out = _count(input_tokens), _count(output_tokens)
        if given_in is None or given_out is None:
            entry.calls_without_counts += 1
            return
        entry.input_tokens += given_in
        entry.output_tokens += given_out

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

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Abstract base class for LLM adapters.

All LLM providers (Claude, OpenAI, Gemini, LiteLLM) implement the
:class:`LLMAdapter` interface defined here.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from ..models import Impact, NewsArticle, Stake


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


@dataclass(frozen=True)
class OrganisationMention:
    """Something an article concerns, and what the article says about it.

    Named for organisations (ADR-0023); topics and places (ADR-0031) take the
    same shape, through the :data:`Mention` alias.
    """

    name: str
    statement: str


#: A named thing and what one article says about it (ADR-0031).
Mention = OrganisationMention


@dataclass
class ArticleMentions:
    """What the model extracted from one article for the knowledge base (ADR-0023).

    Attributes:
        article: The article, as it was passed in.
        organisations: Each organisation it concerns, with a one-sentence
            statement; at most once per name, ignoring case.
        themes: Which of the reader's profile ``interests`` it concerns,
            each spelt exactly as in the profile.
        topics: What it is about, each a short noun phrase with a statement
            (ADR-0031); at most five, once per name ignoring case.
        places: The places it concerns, each with what happens there
            (ADR-0031); at most five, once per name ignoring case.
    """

    article: NewsArticle
    organisations: list[OrganisationMention] = field(default_factory=list)
    themes: list[str] = field(default_factory=list)
    topics: list[Mention] = field(default_factory=list)
    places: list[Mention] = field(default_factory=list)


@dataclass(frozen=True)
class AnswerSentence:
    """One sentence of an answer and the articles it draws on (ADR-0024).

    ``articles`` are 1-based numbers into :attr:`KBAnswer.articles`, at least
    one, each once, in the order the model gave them.
    """

    text: str
    articles: tuple[int, ...]


@dataclass(frozen=True)
class AnswerSection:
    """A part of an answer: an optional heading and its sentences (ADR-0032)."""

    heading: str | None
    sentences: tuple[AnswerSentence, ...]


@dataclass
class KBAnswer:
    """The validated answer to a question about the knowledge base (ADR-0024).

    Attributes:
        articles: The articles the model was given, as they were passed in.
        answerable: Whether the model said the articles answer the question.
        sentences: Every sentence that survived validation, each citing at
            least one of ``articles``, in order: all sections' sentences.
        sections: The sentences grouped under headings (ADR-0032). Empty for
            an adapter that returns sentences alone; :meth:`parts` then shows
            them as one section without a heading.
        suggestions: Daily Scout's inferences from the articles, each citing
            the articles it builds on (ADR-0032).
    """

    articles: list[NewsArticle]
    answerable: bool = False
    sentences: list[AnswerSentence] = field(default_factory=list)
    sections: list[AnswerSection] = field(default_factory=list)
    suggestions: list[AnswerSentence] = field(default_factory=list)

    @property
    def answered(self) -> bool:
        """True when there is something to show: answerable, with a sentence."""
        return self.answerable and bool(self.sentences)

    def parts(self) -> list[AnswerSection]:
        """The sections, or every sentence as one section without a heading."""
        if self.sections:
            return list(self.sections)
        return [AnswerSection(None, tuple(self.sentences))] if self.sentences else []

    def cited(self) -> list[int]:
        """The article numbers cited anywhere, suggestions included, ascending."""
        return sorted(
            {
                n
                for sentence in self.sentences + self.suggestions
                for n in sentence.articles
            }
        )


@dataclass
class QuestionPlan:
    """How to search the knowledge base for one question (ADR-0032, 1. Planning).

    Validated before use: it can only steer which stored articles are
    selected, never add one.

    Attributes:
        terms: Words and short phrases an answering article would use.
        areas: The world areas the question asks about or compares.
        focus_area: The area the reader wants to apply what they learn to.
        since_days: How recent the articles should be, or ``None``.
        wants_suggestions: Whether the question asks what to do or apply.
    """

    terms: list[str] = field(default_factory=list)
    areas: list[str] = field(default_factory=list)
    focus_area: str | None = None
    since_days: int | None = None
    wants_suggestions: bool = False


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

    def extract_mentions(
        self,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> list[ArticleMentions]:
        """Extract organisations and themes from delivered articles (ADR-0023).

        Not abstract, so an adapter written before the knowledge base keeps
        working; ``dailyscout kb build`` reports that it is unsupported.

        Args:
            articles: Delivered articles, with their stored summaries and
                reasoning.
            config: Pipeline configuration dictionary.

        Returns:
            One entry per article whose batch was answered, empty when the
            model named nothing valid for it. An article missing from the
            result was not processed, so it can be sent again.
        """
        raise NotImplementedError(
            f"{type(self).__name__} does not support the knowledge base"
        )

    def assess_impact(
        self,
        articles: list[NewsArticle],
        stakes: list[Stake],
        earlier: list[Impact],
        config: dict[str, Any],
    ) -> list[Impact]:
        """Judge what *articles* mean for the reader's *stakes* (ADR-0034).

        Not abstract, so an adapter written before stakes keeps working; a
        configuration with stakes is then refused before fetching.

        Args:
            articles: The articles marked while scoring, with their text.
            stakes: The stakes watched.
            earlier: Impacts already recorded, newest first, so that one event
                is not reported twice.
            config: Pipeline configuration dictionary.

        Returns:
            One :class:`~dailyscout.models.Impact` per event and stake, its
            quote checked against the article, and one of level ``none`` per
            article set aside, with the reason. An article in none of them was
            not judged, so it can be sent again. A failed call is logged, not
            raised.
        """
        raise NotImplementedError(
            f"{type(self).__name__} does not support impact on stakes"
        )

    def plan_question(self, question: str, config: dict[str, Any]) -> QuestionPlan:
        """Plan the search for *question*, with one small call (ADR-0032).

        Not abstract, so an adapter written before planning keeps working;
        asking then searches by the question's own words.

        Returns:
            The validated plan. Raises if the provider call fails.
        """
        raise NotImplementedError(
            f"{type(self).__name__} does not support planning a question"
        )

    def answer_question(
        self,
        question: str,
        articles: list[NewsArticle],
        config: dict[str, Any],
    ) -> KBAnswer:
        """Answer *question* from *articles* alone, citing them (ADR-0024).

        Not abstract, so an adapter written before asking keeps working;
        asking reports that it is unsupported.

        Args:
            question: The reader's question, at most 500 characters.
            articles: The selected articles, numbered from 1 in this order.
            config: Pipeline configuration dictionary.

        Returns:
            The validated answer: every sentence cites at least one of
            *articles*. Raises if the provider call fails.
        """
        raise NotImplementedError(
            f"{type(self).__name__} does not support asking the knowledge base"
        )

    def describe_video(self, url: str, config: dict[str, Any]) -> str | None:
        """Watch the public video at *url* and say what it says (ADR-0027).

        Not abstract: only an adapter whose provider can watch a video by its
        address implements it. The account is untrusted text derived from a
        third party's video, like any article text.

        Args:
            url: A public YouTube video's address.
            config: Pipeline configuration; ``youtube_video_model`` names the
                model, and ``article_text_max_chars`` caps the account.

        Returns:
            A plain-text account of the video, or ``None`` when the model gave
            none. Raises if the provider call fails.
        """
        raise NotImplementedError(f"{type(self).__name__} cannot watch videos")

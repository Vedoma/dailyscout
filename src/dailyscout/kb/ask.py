# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Asking the knowledge base: ``dailyscout kb ask`` (ADR-0024).

:func:`search` and :func:`ask` are shared with the MCP server, so the command
and the server select the same articles and validate answers the same way
(``@AC-ask-8``). Nothing here writes: the store is read and the answer printed.
"""

from __future__ import annotations

import json
import logging
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import click

from ..config import ConfigError, load_config
from ..llm._answer import CONTEXT_KEY, check_question
from ..llm.base import KBAnswer, LLMAdapter, QuestionPlan
from ..plugins import (
    AdapterNotFoundError,
    MissingCredentialError,
    create_llm,
    create_store,
)
from ..safe_text import is_web_link, markdown_link, markdown_text
from ..stakes import named_stakes
from ..store.base import ArticleStore, StoreError
from .figures import Figures, describe, figures
from .select import KBDocument, documents, select

logger = logging.getLogger(__name__)

NO_KNOWLEDGE_BASE = (
    "No knowledge base has been built yet. Run `dailyscout kb build` first."
)
NOTHING = "The knowledge base holds nothing about this question."
UNANSWERED = (
    "The knowledge base does not answer this question: {count} stored article(s) "
    "matched its words, but the model found no answer in them."
)


class AskError(RuntimeError):
    """Asking could not be done; the message says why, in one line."""


@dataclass
class AskResult:
    """What one question selected and, when a model was asked, its answer."""

    question: str
    selected: list[KBDocument]
    answer: KBAnswer | None = None
    #: the validated plan, when one was made (ADR-0032)
    plan: QuestionPlan | None = None

    @property
    def figures(self) -> Figures:
        """What the answer is based on, counted from the selection (ADR-0032)."""
        return figures(self.selected, self.plan.areas if self.plan else None)

    @property
    def status(self) -> str:
        """``nothing`` (no call made), ``answered`` or ``unanswered``."""
        if self.answer is None:
            return "nothing"
        return "answered" if self.answer.answered else "unanswered"

    def sources(self) -> list[tuple[int, KBDocument]]:
        """The cited articles, renumbered from 1 in their selection order."""
        if self.answer is None:
            return []
        return [
            (shown, self.selected[number - 1])
            for shown, number in enumerate(self.answer.cited(), 1)
        ]

    def _shown(self) -> dict[int, int]:
        if self.answer is None:
            return {}
        return {number: i for i, number in enumerate(self.answer.cited(), 1)}

    def renumbered(self) -> list[tuple[str, list[int]]]:
        """Each sentence with its citations as :meth:`sources` numbers them."""
        if self.answer is None:
            return []
        shown = self._shown()
        return [
            (sentence.text, [shown[n] for n in sentence.articles])
            for sentence in self.answer.sentences
        ]

    def sections(self) -> list[tuple[str | None, list[tuple[str, list[int]]]]]:
        """Each section's heading and sentences, renumbered as :meth:`sources`."""
        if self.answer is None:
            return []
        shown = self._shown()
        return [
            (
                part.heading,
                [(s.text, [shown[n] for n in s.articles]) for s in part.sentences],
            )
            for part in self.answer.parts()
        ]

    def suggestions(self) -> list[tuple[str, list[int]]]:
        """Each suggestion with its citations, renumbered as :meth:`sources`."""
        if self.answer is None:
            return []
        shown = self._shown()
        return [
            (s.text, [shown[n] for n in s.articles]) for s in self.answer.suggestions
        ]


def open_store(config: dict[str, Any]) -> ArticleStore:
    """Create and open the configured store; :class:`AskError` if it cannot."""
    try:
        store: ArticleStore = create_store(config)
        store.open(config)
    except (AdapterNotFoundError, StoreError) as exc:
        raise AskError(str(exc)) from None
    return store


def search(
    store: ArticleStore,
    config: dict[str, Any],
    query: str,
    limit: int | None = None,
    plan: QuestionPlan | None = None,
) -> list[KBDocument]:
    """The articles *query* selects, best first; no model is called.

    At most ``kb_ask_max_articles``, or *limit* when that is smaller. With a
    *plan* (ADR-0032), its search terms widen the query.
    """
    return _select(load_documents(store), config, query, limit, plan)


def load_documents(store: ArticleStore) -> list[KBDocument]:
    """Every stored document; :class:`AskError` when nothing has been built."""
    try:
        snapshot = store.kb_snapshot()
    except NotImplementedError as exc:
        raise AskError(f"{exc}.") from None
    if not snapshot.citations:
        raise AskError(NO_KNOWLEDGE_BASE)
    texts = store.kb_article_texts([c.link for c in snapshot.citations])
    return documents(snapshot, texts)


def _select(
    docs: list[KBDocument],
    config: dict[str, Any],
    query: str,
    limit: int | None = None,
    plan: QuestionPlan | None = None,
) -> list[KBDocument]:
    bound: int = config.get("kb_ask_max_articles", 30)
    if limit is not None:
        bound = max(1, min(limit, bound))
    return select(docs, query, bound, plan, datetime.now(timezone.utc))


def _create_llm(config: dict[str, Any]) -> LLMAdapter:
    try:
        llm: LLMAdapter = create_llm(config)
    except (AdapterNotFoundError, MissingCredentialError, ImportError) as exc:
        raise AskError(str(exc)) from None
    if type(llm).answer_question is LLMAdapter.answer_question:
        raise AskError(
            f"{type(llm).__name__} does not support asking the knowledge base."
        )
    return llm


def _plan(
    llm: LLMAdapter, question: str, config: dict[str, Any]
) -> QuestionPlan | None:
    """The validated plan, or ``None``: asking goes on by the question's words.

    A provider without planning, a failed call or an unusable answer is logged,
    never fatal (``@AC-research-2``).
    """
    if getattr(type(llm), "plan_question", None) in (None, LLMAdapter.plan_question):
        logger.info(
            "%s does not plan questions; searching by the question's words.",
            type(llm).__name__,
        )
        return None
    try:
        return llm.plan_question(question, config)
    except Exception as exc:  # noqa: BLE001 - any failure falls back, logged
        logger.warning(
            "Planning the question failed (%s); searching by its own words.", exc
        )
        return None


def ask(
    store: ArticleStore,
    config: dict[str, Any],
    question: str,
    keep_usage: bool = True,
) -> AskResult:
    """Select the articles for *question* and, if any, ask the model once.

    With *keep_usage*, the call's usage is kept in the store's ledger
    (ADR-0026). The MCP server passes ``False``: it writes nothing.

    Raises:
        AskError: The question is unusable, no knowledge base has been built,
            or the store, the provider or the call failed.
    """
    try:
        question = check_question(question)
    except ValueError as exc:
        raise AskError(str(exc)) from None

    from ..pipeline import _keep_prompts_out_of_the_log, _log_usage

    # What a stake the question names depends on is searched for too, plan or
    # not. Its description goes to the model that plans, so no library may log
    # the request (ADR-0036).
    watched, ended = named_stakes(question, config)
    if watched:
        _keep_prompts_out_of_the_log()

    # With planning on (the default), one small call turns the question into
    # search terms first (ADR-0032); off, a question that matches nothing
    # costs nothing (@AC-research-10).
    # Read first, so a missing knowledge base costs no call.
    docs = load_documents(store)
    llm: LLMAdapter | None = None
    plan: QuestionPlan | None = None
    try:
        if config.get("kb_ask_plan", True):
            llm = _create_llm(config)
            plan = _plan(llm, question, config)
        if depends_on := [d for s in [*watched, *ended] for d in s.depends_on]:
            plan = plan or QuestionPlan()
            plan.terms += [d for d in depends_on if d not in plan.terms]
        selected = _select(docs, config, question, plan=plan)
        if not selected:
            return AskResult(question, [], plan=plan)
        if llm is None:
            llm = _create_llm(config)
        # What asking knows, for the answer's prompt (ADR-0032): the figures
        # counted by code, and whether and where to suggest.
        context = {
            "figures": describe(figures(selected, plan.areas if plan else None)),
            "suggestions": bool(plan and plan.wants_suggestions),
            "focus_area": plan.focus_area if plan else None,
            "areas": list(plan.areas) if plan else [],
        }
        try:
            answer = llm.answer_question(
                question,
                [d.to_article() for d in selected],
                {**config, CONTEXT_KEY: context},
            )
        except Exception as exc:  # noqa: BLE001 - reported as one line, exit 1
            raise AskError(f"Asking the model failed: {exc}") from None
    finally:
        if llm is not None:
            _log_usage(llm, config, store if keep_usage else None, "kb ask")
    return AskResult(question, selected, answer, plan=plan)


def plain(text: str | None) -> str:
    """*text* on one line, with every control character removed (``@AC-ask-7``).

    An escape sequence from an article or the model could otherwise move the
    cursor, recolour or erase the terminal, or hide a hyperlink in it.
    """
    visible = "".join(
        " " if ch in "\t\n\r" else ch
        for ch in (text or "")
        if ch in "\t\n\r" or unicodedata.category(ch) != "Cc"
    )
    return " ".join(visible.split())


SUGGESTIONS_LABEL = (
    "Suggestions (Daily Scout's inference from the cited articles, not statements "
    "made by them):"
)


def _numbers(numbers: list[int]) -> str:
    return "[" + ", ".join(str(n) for n in numbers) + "]"


def _seen(citation: Any) -> str:
    return "delivered" if citation.delivered else "read"


def render_text(result: AskResult) -> str:
    """The result as plain text for a terminal."""
    if result.status == "nothing":
        return NOTHING + "\n"
    if result.status == "unanswered":
        return UNANSWERED.format(count=len(result.selected)) + "\n"
    lines: list[str] = []
    for heading, sentences in result.sections():
        if lines:
            lines.append("")
        if heading:
            lines.append(plain(heading))
        lines += [f"{plain(text)} {_numbers(numbers)}" for text, numbers in sentences]
    suggestions = result.suggestions()
    if suggestions:
        lines += ["", SUGGESTIONS_LABEL]
        lines += [
            f"- {plain(text)} {_numbers(numbers)}" for text, numbers in suggestions
        ]
    lines += ["", describe(result.figures), "", "Sources:"]
    for shown, document in result.sources():
        citation = document.citation
        parts = [plain(citation.title) or plain(citation.link)]
        if citation.source:
            parts.append(plain(citation.source))
        where = f" ({', '.join(document.areas)})" if document.areas else ""
        lines.append(
            f"[{shown}] {' — '.join(parts)}, {_seen(citation)} "
            f"{plain(citation.delivered_at[:10])}{where}"
        )
        if is_web_link(citation.link):
            lines.append(f"    {plain(citation.link)}")
    return "\n".join(lines) + "\n"


def render_markdown(result: AskResult) -> str:
    """The result as Markdown, escaped as the knowledge-base pages are (ADR-0023).

    Text from articles and from the model cannot become a link, an image, HTML
    or a heading; only ``http(s)`` article links are live.
    """
    if result.status == "nothing":
        return NOTHING + "\n"
    if result.status == "unanswered":
        return UNANSWERED.format(count=len(result.selected)) + "\n"
    lines = [f"# {markdown_text(plain(result.question))}"]
    for heading, sentences in result.sections():
        lines.append("")
        if heading:
            lines += [f"## {markdown_text(plain(heading))}", ""]
        lines += [
            f"- {markdown_text(plain(text))} {_numbers(numbers)}"
            for text, numbers in sentences
        ]
    suggestions = result.suggestions()
    if suggestions:
        lines += ["", "## Suggestions", "", f"*{SUGGESTIONS_LABEL[:-1]}.*", ""]
        lines += [
            f"- {markdown_text(plain(text))} {_numbers(numbers)}"
            for text, numbers in suggestions
        ]
    lines += ["", markdown_text(describe(result.figures)), "", "## Sources", ""]
    for shown, document in result.sources():
        citation = document.citation
        title = markdown_text(plain(citation.title)) or markdown_text(
            plain(citation.link)
        )
        if is_web_link(citation.link):
            title = f"[{title}]({markdown_link(citation.link)})"
        parts = [title]
        if citation.source:
            parts.append(markdown_text(plain(citation.source)))
        where = f" ({', '.join(document.areas)})" if document.areas else ""
        lines.append(
            f"{shown}. {', '.join(parts)}, {_seen(citation)} "
            f"{markdown_text(plain(citation.delivered_at[:10]))}{where}"
        )
    return "\n".join(lines) + "\n"


def main(
    question: str,
    config_path: str | None = None,
    verbose: bool = False,
    output: str = "text",
) -> int:
    """Answer *question* from the knowledge base; return the exit code (0 or 1)."""
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    try:
        config = load_config(config_path)
    except ConfigError as exc:
        logger.error("%s", exc)
        return 1
    except json.JSONDecodeError as exc:
        logger.error("%s is not valid JSON: %s", config_path or "config.json", exc)
        return 1
    try:
        check_question(question)
    except ValueError as exc:
        logger.error("%s", exc)
        return 1

    try:
        store = open_store(config)
    except AskError as exc:
        logger.error("%s", exc)
        return 1
    try:
        result = ask(store, config, question)
    except AskError as exc:
        logger.error("%s", exc)
        return 1
    finally:
        store.close()

    render = render_markdown if output == "markdown" else render_text
    click.echo(render(result), nl=False)
    return 0

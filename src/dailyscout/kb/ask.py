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
from typing import Any

import click

from ..config import ConfigError, load_config
from ..llm._answer import check_question
from ..llm.base import KBAnswer, LLMAdapter
from ..plugins import (
    AdapterNotFoundError,
    MissingCredentialError,
    create_llm,
    create_store,
)
from ..safe_text import is_web_link
from ..store.base import ArticleStore, StoreError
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

    def renumbered(self) -> list[tuple[str, list[int]]]:
        """Each sentence with its citations as :meth:`sources` numbers them."""
        if self.answer is None:
            return []
        shown = {number: i for i, number in enumerate(self.answer.cited(), 1)}
        return [
            (sentence.text, [shown[n] for n in sentence.articles])
            for sentence in self.answer.sentences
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
) -> list[KBDocument]:
    """The articles *query* selects, best first; no model is called.

    At most ``kb_ask_max_articles``, or *limit* when that is smaller.
    """
    bound: int = config.get("kb_ask_max_articles", 20)
    if limit is not None:
        bound = max(1, min(limit, bound))
    try:
        snapshot = store.kb_snapshot()
    except NotImplementedError as exc:
        raise AskError(f"{exc}.") from None
    if not snapshot.citations:
        raise AskError(NO_KNOWLEDGE_BASE)
    texts = store.kb_article_texts([c.link for c in snapshot.citations])
    return select(documents(snapshot, texts), query, bound)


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
    selected = search(store, config, question)
    if not selected:
        return AskResult(question, [])

    try:
        llm = create_llm(config)
    except (AdapterNotFoundError, MissingCredentialError, ImportError) as exc:
        raise AskError(str(exc)) from None
    if type(llm).answer_question is LLMAdapter.answer_question:
        raise AskError(
            f"{type(llm).__name__} does not support asking the knowledge base."
        )

    from ..pipeline import _log_usage

    try:
        answer = llm.answer_question(
            question, [d.to_article() for d in selected], config
        )
    except Exception as exc:  # noqa: BLE001 - reported as one line, exit 1
        raise AskError(f"Asking the model failed: {exc}") from None
    finally:
        _log_usage(llm, config, store if keep_usage else None, "kb ask")
    return AskResult(question, selected, answer)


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


def render_text(result: AskResult) -> str:
    """The result as plain text for a terminal."""
    if result.status == "nothing":
        return NOTHING + "\n"
    if result.status == "unanswered":
        return UNANSWERED.format(count=len(result.selected)) + "\n"
    lines = [
        f"{plain(text)} [{', '.join(str(n) for n in numbers)}]"
        for text, numbers in result.renumbered()
    ]
    lines += ["", "Sources:"]
    for shown, document in result.sources():
        citation = document.citation
        parts = [plain(citation.title) or plain(citation.link)]
        if citation.source:
            parts.append(plain(citation.source))
        lines.append(
            f"[{shown}] {' — '.join(parts)}, delivered {plain(citation.delivered_at[:10])}"
        )
        if is_web_link(citation.link):
            lines.append(f"    {plain(citation.link)}")
    return "\n".join(lines) + "\n"


def main(question: str, config_path: str | None = None, verbose: bool = False) -> int:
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

    click.echo(render_text(result), nl=False)
    return 0

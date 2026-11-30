# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Extraction for the knowledge base, shared by the built-in adapters (ADR-0023).

Each adapter supplies only how to call its provider and read the tool answer;
the prompt, the batching and the validation of the answer live here, so the
ADR-0019 boundaries are the same whichever model is asked.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

from ..helpers import _call_with_retry
from ..models import NewsArticle
from ..profile import resolve_profile
from ._shared import UNTRUSTED_NOTICE, _article_index, _article_xml, _ignore
from .base import ArticleMentions, OrganisationMention

logger = logging.getLogger(__name__)

TOOL_NAME = "extract_mentions"
TOOL_DESCRIPTION = (
    "Return, for each article, the organisations it concerns and the reader's "
    "interests it matches."
)
MAX_NAME = 80
MAX_STATEMENT = 300


def interests(config: dict[str, Any]) -> list[str]:
    """The reader's profile interests, in profile order."""
    profile, _ = resolve_profile(config)
    return list((profile or {}).get("interests") or [])


def build_extract_system(config: dict[str, Any]) -> str:
    """The extraction system prompt: the task, the reader's interests, the notice."""
    wanted = interests(config)
    if wanted:
        themes = (
            "Then list which of the reader's interests the article concerns, copying "
            "each exactly as written here, or none: " + "; ".join(wanted) + "."
        )
    else:
        themes = "The reader has listed no interests: return an empty themes list."
    return (
        "You build a knowledge base for one reader from news articles they have "
        "already received. For each article, list the organisations it concerns "
        "(companies, regulators, public bodies and other institutions; not people, "
        "products or places). Give each its usual name, in at most "
        f"{MAX_NAME} characters, and one sentence, in at most {MAX_STATEMENT} "
        "characters, stating what this article says about it. Use only what the "
        "article says.\n\n" + themes + "\n\n" + UNTRUSTED_NOTICE
    )


def tool_parameters(config: dict[str, Any]) -> dict[str, Any]:
    """The tool's JSON schema; themes are steered to the profile's interests."""
    theme: dict[str, Any] = {"type": "string"}
    wanted = interests(config)
    if wanted:
        theme["enum"] = wanted
    return {
        "type": "object",
        "properties": {
            "results": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "article_number": {"type": "integer"},
                        "organisations": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "name": {"type": "string", "maxLength": MAX_NAME},
                                    "statement": {
                                        "type": "string",
                                        "maxLength": MAX_STATEMENT,
                                    },
                                },
                                "required": ["name", "statement"],
                            },
                        },
                        "themes": {"type": "array", "items": theme},
                    },
                    "required": ["article_number", "organisations", "themes"],
                },
            }
        },
        "required": ["results"],
    }


def format_articles_for_extraction(articles: list[NewsArticle]) -> str:
    """One ``<article>`` element per article: title, source, summary, reason."""
    return "\n\n".join(
        _article_xml(
            number,
            [
                ("title", article.title),
                ("source", article.source),
                ("summary", article.summary),
                ("reason", article.reasoning),
            ],
        )
        for number, article in enumerate(articles, 1)
    )


def _text(raw: Any, limit: int) -> str | None:
    """*raw* as one line of text of at most *limit* characters, or ``None``."""
    if not isinstance(raw, str):
        return None
    text = " ".join(raw.split())
    return text if 0 < len(text) <= limit else None


def apply_mentions(
    batch: list[NewsArticle], results: Any, wanted: list[str]
) -> list[ArticleMentions]:
    """Validate the model's answer for *batch*; one entry per article, in order.

    As ADR-0019 requires: an entry must name an article of the batch, once.
    An organisation needs a name of at most 80 characters and a statement of
    at most 300, and is kept once per name ignoring case; a theme must equal
    one of *wanted* exactly. Anything else is ignored and logged, and the
    rest of the answer still counts (``@AC-kb-8``).
    """
    found = [ArticleMentions(article=article) for article in batch]
    if not isinstance(results, list):
        _ignore("extraction", results, "results not a list")
        return found
    seen: set[int] = set()
    for entry in results:
        if not isinstance(entry, dict):
            _ignore("extraction", entry, "not an object")
            continue
        idx = _article_index(entry.get("article_number"), len(batch))
        if idx is None:
            _ignore("extraction", entry, "no such article")
            continue
        if idx in seen:
            _ignore("extraction", entry, "article already answered")
            continue
        seen.add(idx)
        mentions = found[idx]
        names: set[str] = set()
        organisations = entry.get("organisations")
        for item in organisations if isinstance(organisations, list) else []:
            name = _text(item.get("name"), MAX_NAME) if isinstance(item, dict) else None
            statement = (
                _text(item.get("statement"), MAX_STATEMENT)
                if isinstance(item, dict)
                else None
            )
            if name is None or statement is None:
                _ignore(
                    "extraction",
                    item,
                    "organisation name or statement missing or too long",
                )
                continue
            if name.casefold() in names:
                continue
            names.add(name.casefold())
            mentions.organisations.append(OrganisationMention(name, statement))
        themes = entry.get("themes")
        for theme in themes if isinstance(themes, list) else []:
            if theme not in wanted:
                _ignore("extraction", theme, "theme not one of the profile's interests")
                continue
            if theme not in mentions.themes:
                mentions.themes.append(theme)
    return found


def extract_in_batches(
    articles: list[NewsArticle],
    config: dict[str, Any],
    model: str,
    request: Callable[[str, str, str], Any],
    parse: Callable[[Any], dict[str, Any] | None],
    record: Callable[[str, Any], None],
) -> list[ArticleMentions]:
    """Send *articles* in batches of ``batch_size``; validate each answer.

    *request* ``(system, prompt, model)`` makes one provider call and returns
    its response, *parse* returns the tool's arguments from it (or ``None``),
    and *record* records its usage (ADR-0020). A batch that fails or carries
    no tool call is logged and left out of the result, so its articles stay
    unextracted and are sent again by a later build.
    """
    batch_size: int = config.get("batch_size", 5)
    max_attempts: int = config.get("retry_max_attempts", 3)
    sleep_s: float = config.get("batch_sleep_seconds", 1.0)
    system = build_extract_system(config)
    wanted = interests(config)
    extracted: list[ArticleMentions] = []

    for start in range(0, len(articles), batch_size):
        batch = articles[start : start + batch_size]
        prompt = (
            f"Call the {TOOL_NAME} tool with one result per article.\n\n"
            + format_articles_for_extraction(batch)
        )
        try:

            def _call(p: str = prompt) -> Any:
                return request(system, p, model)

            response = _call_with_retry(_call, max_attempts=max_attempts)
            record(model, response)
            tool_input = parse(response)
        except Exception as exc:
            logger.error(
                "Extraction failed for the batch at index %d: %s — left for a later build",
                start,
                exc,
            )
            continue
        if not tool_input:
            logger.error(
                "No tool call in the extraction response for the batch at index %d "
                "— left for a later build",
                start,
            )
            continue
        extracted.extend(apply_mentions(batch, tool_input.get("results"), wanted))
        if start + batch_size < len(articles):
            time.sleep(sleep_s)

    logger.info(
        "Extracted mentions from %d of %d article(s)", len(extracted), len(articles)
    )
    return extracted

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Markdown rendering for period reports (ADR-0012, TASK-016).

A report is a document, not a notification, so it renders once to Markdown
rather than per-platform.  ADR-0012 records why extending ``DeliveryAdapter``
was rejected: it would break a shipped contract third parties had only just
gained the ability to implement, make four adapters each reinvent narrative
structure, and still hit Slack's 50-block message cap.

Everything here is **pure**.  No clock is read, no store is touched, no global
is consulted: the same articles and window produce byte-identical output.  That
is what makes ``@AC-report-3`` (a report is reproducible) a real test rather
than an aspiration — and reproducibility is what makes a report quotable, since
one that shifts between runs cannot be cited in a decision.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from ..models import NewsArticle
from ..safe_text import is_web_link, markdown_link, markdown_text

# Rendered in this order when present.  Fixed rather than derived from the data,
# so output cannot vary with dictionary iteration order.
_CATEGORY_ORDER = ("Tech", "Business")
_CATEGORY_HEADINGS = {"Tech": "Tech", "Business": "Business"}
_UNCATEGORISED = "Other"


@dataclass(frozen=True)
class ReportPeriod:
    """The window a report covers.

    Args:
        start: Inclusive start of the window.
        end: Exclusive end of the window.
        truncated_by_retention: Whether the caller asked for a window reaching
            further back than retention kept.  Surfaced in the rendered output
            rather than swallowed: an unflagged clamp makes a long report
            understate its period and read as though the sector went quiet
            (``@AC-report-9``).
    """

    start: datetime
    end: datetime
    truncated_by_retention: bool = False


def render_markdown(
    articles: list[NewsArticle],
    period: ReportPeriod,
    undelivered: list[NewsArticle] | None = None,
    with_text: bool = False,
) -> str:
    """Render ``articles`` as a Markdown report covering ``period``.

    Pure: the same inputs always produce the same output.

    Args:
        articles: Articles to report on, in the order they should appear.
            Ordering is the caller's -- it comes from the store query, not from
            anything decided here.
        period: The window being reported on.
        undelivered: Articles collected in the window but never delivered
            (ADR-0025). Each is listed among the others, by score, marked as
            not delivered, and the header counts them apart.
        with_text: Show each article's stored text below its summary
            (ADR-0027), quoted paragraph by paragraph.

    Returns:
        A Markdown document.  For an empty ``articles`` list this is a statement
        that nothing was delivered, which is a successful answer rather than an
        error (``@AC-report-5``, ``@AC-report-6``).
    """
    lines: list[str] = [
        f"# Daily Scout report: {_format_date(period.start)} to {_format_date(period.end)}",
        "",
    ]

    if period.truncated_by_retention:
        lines += [
            "> Earlier history was not retained, so this report covers only the period still",
            "> stored. Increase `retention_days` to keep more.",
            "",
        ]

    undelivered = undelivered or []
    if not articles and not undelivered:
        lines += ["Nothing was delivered in this period.", ""]
        return "\n".join(lines)

    count = f"{len(articles)} article{'s' if len(articles) != 1 else ''} delivered"
    if undelivered:
        count += f"; {len(undelivered)} more collected but not delivered"
    lines += [f"{count}.", ""]

    # Delivered first among equal scores; sorted() is stable, so the store's
    # order is kept within each and the output stays deterministic.
    marked = [(a, False) for a in articles] + [(a, True) for a in undelivered]
    marked.sort(key=lambda pair: -(pair[0].relevance_score or 0))
    not_delivered = {id(a) for a, flag in marked if flag}
    for category, group in _grouped([a for a, _ in marked]):
        lines.append(f"## {category}")
        lines.append("")
        for article in group:
            lines.extend(_entry(article, id(article) in not_delivered, with_text))
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _grouped(articles: list[NewsArticle]) -> list[tuple[str, list[NewsArticle]]]:
    """Group by category in a fixed order, preserving input order within groups."""
    buckets: dict[str, list[NewsArticle]] = {}
    for article in articles:
        key = (
            article.category if article.category in _CATEGORY_ORDER else _UNCATEGORISED
        )
        buckets.setdefault(key, []).append(article)

    ordered: list[tuple[str, list[NewsArticle]]] = []
    for key in _CATEGORY_ORDER:
        if key in buckets:
            ordered.append((_CATEGORY_HEADINGS[key], buckets[key]))
    # Anything the pipeline did not categorise is still reported.  The digest
    # silently drops these (technical-spec §9, "unexpected category"); a report that did the same
    # would quietly understate the period.
    if _UNCATEGORISED in buckets:
        ordered.append((_UNCATEGORISED, buckets[_UNCATEGORISED]))
    return ordered


def _entry(
    article: NewsArticle, not_delivered: bool = False, with_text: bool = False
) -> list[str]:
    """Render one article. The source link is mandatory (C12)."""
    # Everything but the link is untrusted text: rendered literally, so it
    # cannot add a link, image, HTML or a heading to the report (ADR-0019).
    title = markdown_text(article.title) or "(untitled)"
    heading = (
        f"- **[{title}]({markdown_link(article.link)})**"
        if is_web_link(article.link)
        else f"- **{title}**"
    )

    meta = [markdown_text(article.source)] if article.source else []
    if article.relevance_score:
        meta.append(f"score {article.relevance_score}/10")
    if article.region:
        meta.append(markdown_text(article.region))
    if not_delivered:
        meta.append("collected, not delivered")

    lines = [heading]
    if meta:
        lines.append(f"  {' · '.join(meta)}")
    if article.summary:
        lines.append(f"  {markdown_text(article.summary)}")
    if article.reasoning and article.reasoning.strip():
        # The filter has produced and stored a reason for every article since
        # v0.4.0, and it was never shown. A report is where it belongs: a
        # document read deliberately, not a notification skimmed (ADR-0013).
        lines.append(f"  *Why selected:* {markdown_text(article.reasoning)}")
    if with_text and article.text and article.text.strip():
        # Each paragraph is escaped like any stored field (ADR-0019) and
        # quoted, so the text reads as the original's words, not the report's.
        paragraphs = [p for p in article.text.split("\n") if p.strip()]
        lines.append("")
        for index, paragraph in enumerate(paragraphs):
            if index:
                lines.append("  >")
            lines.append(f"  > {markdown_text(paragraph)}")
        lines.append("")
    return lines


def _format_date(moment: datetime) -> str:
    """Format a date deterministically, independent of locale."""
    return moment.strftime("%Y-%m-%d")

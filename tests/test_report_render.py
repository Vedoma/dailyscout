# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for Markdown report rendering (ADR-0012, TASK-016).

Derived from docs/spec/behavior/period-report.feature, authored before this code.
"""

from datetime import datetime, timezone

from src.dailyscout.models import NewsArticle
from src.dailyscout.report.render import ReportPeriod, render_markdown

START = datetime(2026, 8, 17, tzinfo=timezone.utc)
END = datetime(2026, 9, 16, tzinfo=timezone.utc)


def _period(truncated: bool = False) -> ReportPeriod:
    return ReportPeriod(start=START, end=END, truncated_by_retention=truncated)


def _article(title: str, category: str | None = "Tech", score: int = 7, **kw) -> NewsArticle:
    defaults = dict(
        title=title,
        link=f"https://example.com/{title.lower().replace(' ', '-')}",
        description="d",
        published="2026-09-01",
        source="TestSource",
        region="EMEA",
        relevance_score=score,
        category=category,
        summary=f"Summary of {title}",
    )
    defaults.update(kw)
    return NewsArticle(**defaults)


class TestDeterminism:
    """@AC-report-3 — the property that makes a report quotable."""

    def test_same_input_renders_byte_identical_output(self) -> None:
        articles = [_article("Alpha"), _article("Beta", category="Business")]
        assert render_markdown(articles, _period()) == render_markdown(articles, _period())

    def test_rendering_does_not_mutate_the_input(self) -> None:
        """@AC-report-4 at the renderer's level: a read must stay a read."""
        articles = [_article("Alpha"), _article("Beta", category="Business")]
        before = [(a.title, a.category, a.relevance_score, a.summary) for a in articles]

        render_markdown(articles, _period())

        assert [(a.title, a.category, a.relevance_score, a.summary) for a in articles] == before

    def test_ordering_comes_from_the_input_not_the_renderer(self) -> None:
        first = render_markdown([_article("Aaa"), _article("Zzz")], _period())
        second = render_markdown([_article("Zzz"), _article("Aaa")], _period())
        assert first != second, "renderer re-sorted its input; ordering must be the caller's"
        assert first.index("Aaa") < first.index("Zzz")
        assert second.index("Zzz") < second.index("Aaa")


class TestSourceLinks:
    """C12 — a generated claim carries its source."""

    def test_every_article_links_its_source(self) -> None:
        out = render_markdown([_article("Alpha"), _article("Beta")], _period())
        assert out.count("https://example.com/") == 2

    def test_article_without_a_link_still_renders(self) -> None:
        out = render_markdown([_article("Linkless", link="")], _period())
        assert "Linkless" in out
        assert "]()" not in out, "rendered an empty markdown link"


class TestEmptyPeriods:
    """@AC-report-5, @AC-report-6 — an empty period is an answer, not a failure."""

    def test_empty_list_states_nothing_was_delivered(self) -> None:
        out = render_markdown([], _period())
        assert "Nothing was delivered in this period." in out

    def test_empty_report_still_names_the_period(self) -> None:
        out = render_markdown([], _period())
        assert "2026-08-17" in out and "2026-09-16" in out


class TestRetentionTruncation:
    """@AC-report-9 — never let a clamped window read as a quiet sector."""

    def test_truncation_is_stated_in_the_output(self) -> None:
        out = render_markdown([_article("Alpha")], _period(truncated=True))
        assert "Earlier history was not retained" in out

    def test_untruncated_report_says_nothing_about_retention(self) -> None:
        out = render_markdown([_article("Alpha")], _period(truncated=False))
        assert "not retained" not in out


class TestGrouping:
    def test_categories_render_in_a_fixed_order(self) -> None:
        """Business first in the input must not put Business first in the output."""
        out = render_markdown(
            [_article("B", category="Business"), _article("T", category="Tech")], _period()
        )
        assert out.index("## Tech") < out.index("## Business")

    def test_uncategorised_articles_are_still_reported(self) -> None:
        """The digest silently drops these; a report that did would understate the period."""
        out = render_markdown([_article("Odd", category=None)], _period())
        assert "Odd" in out
        assert "## Other" in out

    def test_article_count_is_stated(self) -> None:
        out = render_markdown([_article("A"), _article("B")], _period())
        assert "2 articles delivered." in out

    def test_single_article_is_not_pluralised(self) -> None:
        assert "1 article delivered." in render_markdown([_article("A")], _period())


class TestPurity:
    def test_renderer_reads_no_clock(self) -> None:
        """A clock read would make output vary between runs, defeating @AC-report-3."""
        import inspect

        import src.dailyscout.report.render as module

        source = inspect.getsource(module)
        body = source.split('"""', 2)[-1]  # skip the module docstring
        assert "datetime.now" not in body
        assert "utcnow" not in body


class TestReasoning:
    """@AC-context-7 — a report says why each article was selected."""

    def test_stored_reason_is_shown(self) -> None:
        article = _article("Alpha", reasoning="Concerns Adyen, on the reader's watch list.")
        out = render_markdown([article], _period())
        assert "*Why selected:* Concerns Adyen, on the reader's watch list." in out

    def test_reason_follows_its_own_article(self) -> None:
        out = render_markdown(
            [_article("Alpha", reasoning="reason A"), _article("Beta", reasoning="reason B")],
            _period(),
        )
        assert out.index("Alpha") < out.index("reason A") < out.index("Beta") < out.index("reason B")

    def test_missing_or_blank_reason_renders_no_empty_label(self) -> None:
        for reasoning in (None, "", "   "):
            out = render_markdown([_article("Alpha", reasoning=reasoning)], _period())
            assert "Why selected" not in out

    def test_rendering_with_reasons_is_still_deterministic(self) -> None:
        """@AC-report-3 must keep holding."""
        articles = [_article("Alpha", reasoning="r1"), _article("Beta", reasoning="r2")]
        assert render_markdown(articles, _period()) == render_markdown(articles, _period())


class TestReasoningEndToEnd:
    """The reason survives the store round-trip into a report."""

    def test_reason_recorded_at_delivery_appears_in_the_report(self, tmp_path) -> None:
        from datetime import timedelta

        from src.dailyscout.report.build import build_report
        from src.dailyscout.store.sqlite import SQLiteArticleStore

        path = str(tmp_path / "articles.db")
        store = SQLiteArticleStore(path=path)
        store.open({})
        store.record_delivery([_article("Alpha", reasoning="Matters to a fintech PM.")])
        store.close()

        articles, period, _ = build_report({"store_path": path}, timedelta(days=1))
        assert "*Why selected:* Matters to a fintech PM." in render_markdown(articles, period)

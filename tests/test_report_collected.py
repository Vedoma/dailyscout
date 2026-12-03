# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""A period report covers everything collected (TASK-060, ADR-0025).

The report half of @AC-schedule-6: articles a scheduled digest left out are
still in the report for those days. A real store; the clock is injected.
"""

import json
from datetime import datetime, timedelta, timezone

from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.models import NewsArticle
from src.dailyscout.report.build import build_report
from src.dailyscout.report.render import ReportPeriod, render_markdown
from src.dailyscout.store.sqlite import SQLiteArticleStore

NOW = datetime.now(timezone.utc)


def _article(n: int, score: int) -> NewsArticle:
    return NewsArticle(
        title=f"Story {n}",
        link=f"https://ex.com/{n}",
        description="",
        published="",
        source="Wire",
        region="",
        relevance_score=score,
        category="Tech",
        summary=f"Summary {n}",
    )


def _seed(path: str) -> None:
    store = SQLiteArticleStore(path=path)
    store.open({})
    store.record_collection(
        [_article(1, 9), _article(2, 5), _article(3, 7)], at=NOW - timedelta(days=2)
    )
    store.record_delivery([_article(1, 9)])
    store.close()


def test_the_report_holds_delivered_and_undelivered_once_each(tmp_path) -> None:
    path = str(tmp_path / "s.db")
    _seed(path)

    delivered, _, undelivered = build_report(
        {"store_path": path}, timedelta(days=7),
        now=datetime.now(timezone.utc) + timedelta(minutes=1),
    )

    assert [a.link for a in delivered] == ["https://ex.com/1"]
    assert [a.link for a in undelivered] == ["https://ex.com/3", "https://ex.com/2"]


def test_the_header_counts_both_and_entries_are_marked(tmp_path) -> None:
    period = ReportPeriod(start=NOW - timedelta(days=7), end=NOW)

    out = render_markdown([_article(1, 9)], period, [_article(3, 7), _article(2, 5)])

    assert "1 article delivered; 2 more collected but not delivered." in out
    titles = [line for line in out.splitlines() if line.startswith("- **")]
    assert [t.split("](")[0] for t in titles] == [
        "- **[Story 1", "- **[Story 3", "- **[Story 2"
    ]
    assert out.count("collected, not delivered") == 2


def test_equal_scores_put_the_delivered_first(tmp_path) -> None:
    period = ReportPeriod(start=NOW - timedelta(days=7), end=NOW)

    out = render_markdown([_article(1, 7)], period, [_article(2, 7)])

    assert out.index("Story 1") < out.index("Story 2")


def test_only_collected_articles_still_make_a_report() -> None:
    period = ReportPeriod(start=NOW - timedelta(days=7), end=NOW)

    out = render_markdown([], period, [_article(2, 5)])

    assert "0 articles delivered; 1 more collected but not delivered." in out
    assert "Nothing was delivered" not in out


def test_without_collected_articles_the_output_is_unchanged() -> None:
    period = ReportPeriod(start=NOW - timedelta(days=7), end=NOW)

    assert render_markdown([_article(1, 9)], period, []) == render_markdown(
        [_article(1, 9)], period
    )


def test_the_command_reports_them(tmp_path) -> None:
    path = str(tmp_path / "s.db")
    _seed(path)
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"store_path": path}))

    result = CliRunner().invoke(cli, ["report", "--since", "7d", "--config", str(config)])

    assert result.exit_code == 0, result.output
    assert "1 article delivered; 2 more collected but not delivered." in result.output
    assert "Story 3" in result.output

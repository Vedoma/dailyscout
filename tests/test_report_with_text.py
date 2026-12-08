# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""`report --with-text` shows stored text (TASK-071, ADR-0027, @AC-pub-10)."""

import json
from datetime import datetime, timedelta, timezone

from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.models import NewsArticle
from src.dailyscout.report.render import ReportPeriod, render_markdown
from src.dailyscout.store.sqlite import SQLiteArticleStore

NOW = datetime.now(timezone.utc)
PERIOD = ReportPeriod(start=NOW - timedelta(days=7), end=NOW)


def _article(text: str | None) -> NewsArticle:
    return NewsArticle(
        title="Acme raises prices",
        link="https://acme.substack.com/p/prices",
        description="",
        published="",
        source="Acme Weekly",
        region="",
        relevance_score=8,
        category="Business",
        summary="Acme raised prices.",
        text=text,
    )


def test_the_text_follows_the_summary_paragraph_by_paragraph() -> None:
    out = render_markdown([_article("First paragraph.\n\nSecond one.")], PERIOD, with_text=True)

    assert "  > First paragraph.\n  >\n  > Second one." in out
    assert out.index("Acme raised prices.") < out.index("> First paragraph.")
    assert "(https://acme.substack.com/p/prices)" in out


def test_the_text_is_rendered_literally() -> None:
    """ADR-0019: stored text cannot add a link, image, HTML or heading."""
    out = render_markdown(
        [_article("# Not a heading\n[click](https://evil.example) <b>bold</b> ![x](y)")],
        PERIOD,
        with_text=True,
    )

    assert "  > \\# Not a heading" in out
    assert "\\[click\\]" in out and "&lt;b&gt;" in out and "\\!\\[x\\]" in out
    # The closing bracket is escaped, so no link can form.
    assert "\\](https://evil.example)" in out


def test_without_the_flag_nothing_changes() -> None:
    article = _article("Some text.")

    assert render_markdown([article], PERIOD) == render_markdown([_article(None)], PERIOD)
    assert "Some text." not in render_markdown([article], PERIOD)


def test_an_article_without_text_shows_none() -> None:
    out = render_markdown([_article(None)], PERIOD, with_text=True)

    assert ">" not in out.split("Acme raised prices.")[1]


def test_the_command_end_to_end(tmp_path) -> None:
    db = str(tmp_path / "s.db")
    store = SQLiteArticleStore(path=db)
    store.open({})
    store.record_delivery([_article("Stored full post.")])
    store.close()
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"store_path": db}))

    plain = CliRunner().invoke(cli, ["report", "--since", "7d", "--config", str(config)])
    full = CliRunner().invoke(
        cli, ["report", "--since", "7d", "--with-text", "--config", str(config)]
    )

    assert plain.exit_code == 0 and full.exit_code == 0, full.output
    assert "Stored full post." not in plain.output
    assert "  > Stored full post." in full.output

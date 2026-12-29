# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""``dailyscout impact`` (ADR-0036, TASK-122; @AC-coverage-4, @AC-coverage-7)."""

import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.impact_report import events
from src.dailyscout.models import (
    Coverage,
    Impact,
    ImpactCheck,
    NewsArticle,
    SourceCheck,
)
from src.dailyscout.store.sqlite import SQLiteArticleStore

NOW = datetime.now(timezone.utc)
DAY = timedelta(days=1)
CLINIC = {"name": "Clinic app in Germany", "about": "SECRET-ABOUT", "depends_on": ["SECRET-DEP"]}
SHOP = {"name": "Online shop", "about": "Sells mugs", "until": "2026-01-01"}


def _art(n: int, **over) -> NewsArticle:
    values = {
        "title": f"Title {n}",
        "link": f"https://example.org/{n}",
        "description": "",
        "published": "",
        "source": f"Source {n}",
        "region": "",
    }
    return NewsArticle(**{**values, **over})


def _impact(effect: str, *articles, stake="Clinic app in Germany", **over) -> Impact:
    values = {"quote": f"Quote for {effect}.", "confirmed": True, **over}
    return Impact(stake, "direct", effect, list(articles) or [_art(1)], **values)


@pytest.fixture()
def world(tmp_path):
    """A store and a configuration; ``record`` writes, ``ask`` runs the command."""

    class World:
        path = tmp_path / "s.db"
        config = {"store_path": str(path), "stakes": [CLINIC, SHOP]}

        def record(self, method, *args):
            store = SQLiteArticleStore(str(self.path))
            store.open({})
            try:
                return getattr(store, method)(*args)
            finally:
                store.close()

        def ask(self, *args, code=0) -> str:
            path = tmp_path / "config.json"
            path.write_text(json.dumps(self.config))
            result = CliRunner().invoke(cli, ["impact", "--config", str(path), *args])
            assert result.exit_code == code, result.output
            return result.output

    return World()


class TestImpacts:
    def test_they_are_listed_by_stake_newest_first(self, world) -> None:
        """@AC-coverage-7"""
        world.record("record_impacts", [_impact("Older", _art(1))], [], NOW - 9 * DAY)
        world.record("record_impacts", [_impact("Newer", _art(2))], [], NOW - 2 * DAY)
        shop = _impact("Shop", _art(3), stake="Online shop", quote=None, confirmed=False)
        world.record("record_impacts", [shop], [], NOW - DAY)
        out = world.ask()
        day = f"{NOW - 2 * DAY:%Y-%m-%d}"
        assert (
            f"  {day}  Direct impact: Newer\n"
            "    “Quote for Newer.”\n"
            "    - Title 2 (Source 2)\n"
            "      https://example.org/2\n"
        ) in out
        order = ["Clinic app in Germany", "Newer", "Older", "Online shop", "Shop"]
        assert [out.index(part) for part in order] == sorted(map(out.index, order))
        assert "Direct impact, unconfirmed: Shop\n    No sentence in the articles" in out

    def test_a_later_report_is_shown_under_its_event(self, world) -> None:
        [first] = world.record(
            "record_impacts", [_impact("The rule changed", _art(1))], [], NOW - 5 * DAY
        )
        again = _impact("The rule changed", _art(2), repeats=first.id)
        world.record("record_impacts", [again], [], NOW - 3 * DAY)
        out = world.ask()
        assert out.count("The rule changed") == 2  # its effect and its quote, once each
        assert (
            f"    Also reported on {NOW - 3 * DAY:%Y-%m-%d}:\n      - Title 2" in out
        )

    def test_one_whose_event_is_older_than_the_window_stands_alone(self, world) -> None:
        [first] = world.record(
            "record_impacts", [_impact("Rule", _art(1))], [], NOW - 40 * DAY
        )
        again = _impact("Rule, again", _art(2), repeats=first.id)
        world.record("record_impacts", [again], [], NOW - 3 * DAY)
        out = world.ask("--since", "30d")
        assert "Direct impact: Rule, again" in out and "Title 1" not in out

    def test_events_keep_every_report(self) -> None:
        old = _impact("a", id=1, found_at=NOW - 3 * DAY)
        mid = _impact("b", id=2, found_at=NOW - 2 * DAY)
        rep = _impact("a", id=3, found_at=NOW - DAY, repeats=1)
        assert [(e.impact.id, [r.id for r in e.others]) for e in events([rep, mid, old])] == [
            (2, []),
            (1, [3]),
        ]

    def test_it_ends_with_what_was_checked(self, world) -> None:
        sources = [SourceCheck("A", True, 3), SourceCheck("B", False)]
        for days in (40, 20, 10):
            world.record(
                "record_coverage",
                Coverage(NOW - days * DAY, sources, 3, 3, 3, near_misses=1),
            )
        last = world.ask("--since", "30d").rstrip().splitlines()[-1]
        since = NOW - 20 * DAY
        assert last == (
            f"Checked since {since.day} {since:%B, %H:%M} UTC: 6 new articles from 1 of "
            "2 sources, in 2 runs. 2 came close to a stake; to read them: dailyscout "
            "impact --near-misses. Did not answer: B."
        )

    def test_nothing_recorded_is_an_answer(self, world) -> None:
        out = world.ask()
        assert out.count("Nothing recorded in this period.") == 2
        assert "No run with stakes was recorded in this period." in out


class TestWhichStake:
    @pytest.fixture(autouse=True)
    def _recorded(self, world) -> None:
        impacts = [
            _impact("Clinic"),
            _impact("Shop", stake="Online shop"),
            _impact("Gone", stake="A removed stake"),
        ]
        world.record("record_impacts", impacts, [], NOW - DAY)

    @pytest.mark.parametrize(
        ("name", "effect"),
        [
            ("clinic APP  in germany", "Clinic"),
            ("Online shop", "Shop"),  # has ended
            ("A removed stake", "Gone"),
        ],
    )
    def test_one_can_be_named(self, world, name, effect) -> None:
        out = world.ask("--stake", name)
        assert f"Direct impact: {effect}\n" in out
        assert out.count("Direct impact:") == 1

    def test_an_unknown_one_is_refused_naming_the_others(self, world, caplog) -> None:
        world.ask("--stake", "Nope", code=1)
        assert "There is no stake 'Nope'. Set or recorded: " in caplog.text
        assert "Clinic app in Germany, Online shop, A removed stake." in caplog.text

    def test_without_stakes_it_says_how_to_set_them(self, world, tmp_path) -> None:
        world.config = {"store_path": str(tmp_path / "other.db")}
        assert world.ask().startswith("No stakes are set, and none was ever recorded.")

    def test_a_period_it_does_not_understand_is_a_usage_error(self, world) -> None:
        assert "--since" in world.ask("--since", "soon", code=2)


class TestNearMisses:
    def test_each_is_listed_with_its_reason(self, world) -> None:
        """@AC-coverage-4"""
        checks = [
            ImpactCheck("https://example.org/1", ["Clinic app in Germany"], "aside", "Only a proposal", _art(1)),
            ImpactCheck("https://example.org/2", ["Online shop"], "aside", "", _art(2)),
            ImpactCheck("https://example.org/3", ["Online shop"], "impact", "", _art(3)),
        ]
        world.record("record_impacts", [], checks, NOW - DAY)
        out = world.ask("--near-misses")
        assert (
            f"{NOW - DAY:%Y-%m-%d}  Clinic app in Germany\n"
            "  - Title 1 (Source 1)\n"
            "    https://example.org/1\n"
            "    Set aside: Only a proposal\n"
        ) in out
        assert "Set aside: no reason given" in out and "Title 3" not in out
        only = world.ask("--near-misses", "--stake", "online shop")
        assert "Title 2" in only and "Title 1" not in only


class TestSafety:
    HOSTILE = "\x1b[31m[click](https://evil.example) <b>x</b>\n# Heading"

    def _hostile(self, world) -> None:
        article = _art(1, title=self.HOSTILE, link="javascript:alert(1)", source=self.HOSTILE)
        impact = _impact(self.HOSTILE, article, quote=self.HOSTILE)
        check = ImpactCheck("javascript:x", ["Online shop"], "aside", self.HOSTILE, article)
        world.record("record_impacts", [impact], [check], NOW - DAY)

    @pytest.mark.parametrize("view", [[], ["--near-misses"]])
    def test_text_from_articles_and_the_model_stays_text(self, world, view) -> None:
        self._hostile(world)
        text = world.ask(*view)
        assert "\x1b" not in text and "\n# Heading" not in text
        assert "javascript:" not in text
        markdown = world.ask(*view, "--format", "markdown")
        # An escaped bracket is literal, so what follows it is no link.
        assert not re.search(r"(?<!\\)\]\(https://evil", markdown)
        assert "<b>" not in markdown
        assert "\n# Heading" not in markdown and "javascript:" not in markdown

    def test_markdown_links_the_articles(self, world) -> None:
        world.record("record_impacts", [_impact("Effect")], [], NOW - DAY)
        out = world.ask("--format", "markdown")
        assert "## Clinic app in Germany\n\n- **" in out
        assert ", Direct impact:** Effect  \n  “Quote for Effect.”\n" in out
        assert "    - [Title 1](https://example.org/1) (Source 1)\n" in out

    def test_it_needs_no_key_and_writes_nothing(self, world, monkeypatch) -> None:
        for name in ("ANTHROPIC_API_KEY", "SLACK_WEBHOOK_URL"):
            monkeypatch.delenv(name, raising=False)
        self._hostile(world)
        before = hashlib.sha256(Path(world.path).read_bytes()).hexdigest()
        world.ask()
        world.ask("--near-misses")
        assert hashlib.sha256(Path(world.path).read_bytes()).hexdigest() == before

    def test_what_describes_a_stake_is_never_shown(self, world) -> None:
        world.record("record_impacts", [_impact("Effect")], [], NOW - DAY)
        for args in ([], ["--near-misses"], ["--format", "markdown"]):
            assert "SECRET" not in world.ask(*args)

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Alerts, digests with impacts and quiet notes on each platform (ADR-0035).

Derived from docs/spec/behavior/alerts.feature and impact.feature.
"""

import json
import re
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.delivery._briefing import NO_QUOTE
from src.dailyscout.delivery.base import DeliveryAdapter
from src.dailyscout.delivery.email import EmailAdapter
from src.dailyscout.delivery.googlechat import GoogleChatAdapter
from src.dailyscout.delivery.slack import SlackAdapter
from src.dailyscout.delivery.teams import TeamsAdapter
from src.dailyscout.models import Briefing, Impact
from tests.conftest import make_article

ADAPTERS = {
    "slack": lambda: SlackAdapter(webhook_url="https://hooks.example/x"),
    "teams": lambda: TeamsAdapter(webhook_url="https://hooks.example/x"),
    "googlechat": lambda: GoogleChatAdapter(webhook_url="https://hooks.example/x"),
    "email": lambda: EmailAdapter("smtp.ex", 587, "u", "p", "a@ex.com", ["b@ex.com"]),
}
every_platform = pytest.mark.parametrize("name", list(ADAPTERS))

RULES = make_article(
    title="Rules now cover clinics", link="https://ex.com/1", source="Law"
)
DUTY = make_article(
    title="Clinics face a new duty", link="https://ex.com/2", source="IT"
)
AUDIT = make_article(title="Audit proposed", link="https://ex.com/3", source="Policy")
STORY = make_article(title="A faster database", link="https://ex.com/9", source="Data")

DIRECT = Impact(
    "Clinic app",
    "direct",
    "Certification is needed before launch.",
    [RULES, DUTY],
    "Software used in clinics must be certified.",
    True,
)
POSSIBLE = Impact(
    "Clinic app",
    "possible",
    "A yearly audit may follow.",
    [AUDIT],
    "If adopted, a yearly audit.",
    True,
)
UNCONFIRMED = Impact("Online shop", "possible", "Fees may rise.", [AUDIT])
CHECKED = "Checked since 24 December: 312 articles.\nDid not answer: Example Journal."


def _payload(name: str, briefing: Briefing):
    """The message; for an email, its subject and both parts."""
    message = ADAPTERS[name]().format_briefing(briefing)
    if name != "email":
        return message
    # Decoded as a mail client would, by the character set each part declares.
    plain, body = (
        part.get_payload(decode=True).decode(part.get_content_charset())
        for part in message.get_payload()
    )
    return {"subject": message["Subject"], "plain": plain, "html": body}


def _texts(name: str, briefing: Briefing) -> list[str]:
    """What a reader reads, once per way the message can be read."""
    payload = _payload(name, briefing)
    if name == "slack":
        parts = [
            (b.get("text") or b["elements"][0])["text"]
            for b in payload["blocks"]
            if b["type"] != "divider"
        ]
        return ["\n".join(parts)]
    if name == "teams":
        body = payload["attachments"][0]["content"]["body"]
        lines = [
            "".join(r["text"] for r in b["inlines"]) if "inlines" in b else b["text"]
            for b in body
        ]
        return ["\n".join(lines)]
    if name == "googlechat":
        return [payload["text"]]
    return [payload["plain"], payload["html"]]


def _in_order(text: str, *parts: str) -> None:
    at = -1
    for part in parts:
        found = text.find(part, at + 1)
        assert found > at, f"{part!r} is missing or out of order in:\n{text}"
        at = found


class TestSnapshots:
    @every_platform
    def test_an_alert(self, name, snapshot) -> None:
        """@AC-alert-1"""
        assert _payload(name, Briefing("Alert — Clinic app", [DIRECT])) == snapshot

    @every_platform
    def test_a_digest_with_impacts(self, name, snapshot) -> None:
        """@AC-impact-1, @AC-impact-3"""
        impacts = [UNCONFIRMED, POSSIBLE, DIRECT]
        briefing = Briefing("Digest — 1 January 2026", impacts, [STORY], CHECKED)
        assert _payload(name, briefing) == snapshot

    @every_platform
    def test_a_quiet_note(self, name, snapshot) -> None:
        note = f"Nothing affected your stakes.\n{CHECKED}"
        assert _payload(name, Briefing("Digest", coverage=note)) == snapshot


class TestWhatIsSaid:
    @every_platform
    def test_an_alert_says_what_how_and_on_what_evidence(self, name) -> None:
        """@AC-alert-1"""
        payload = json.dumps(_payload(name, Briefing("Alert", [DIRECT])))
        for text in _texts(name, Briefing("Alert", [DIRECT])):
            _in_order(
                text,
                "Clinic app",
                "Direct impact",
                "Certification is needed before launch.",
                "“Software used in clinics must be certified.”",
                "Reported by 2 articles",
                "Rules now cover clinics",
                "Clinics face a new duty",
            )
        assert "https://ex.com/1" in payload and "https://ex.com/2" in payload

    @every_platform
    def test_impacts_come_first_by_stake_with_direct_ones_before_possible(
        self, name
    ) -> None:
        """@AC-impact-1, @AC-impact-3"""
        briefing = Briefing("Digest", [UNCONFIRMED, POSSIBLE, DIRECT], [STORY], CHECKED)
        for text in _texts(name, briefing):
            _in_order(
                text,
                "Clinic app",
                "Direct impact",
                "Possible impact",
                "A yearly audit may follow.",
                "Online shop",
                "Possible impact, unconfirmed",
                "Fees may rise.",
                NO_QUOTE,
                "A faster database",
                "Checked since 24 December",
                "Did not answer: Example Journal.",
            )
            assert text.count("Clinic app") == 1

    @every_platform
    def test_a_quote_that_was_not_found_is_never_shown(self, name) -> None:
        """@AC-impact-4: even if one reached the adapter"""
        doubtful = Impact("Clinic app", "possible", "E", [AUDIT], "Invented.", False)
        for text in _texts(name, Briefing("Digest", [doubtful])):
            assert "Invented" not in text
            assert "unconfirmed" in text and NO_QUOTE in text

    @every_platform
    def test_a_quiet_note_is_only_the_statement(self, name) -> None:
        for text in _texts(name, Briefing("Digest", coverage="Nothing happened.")):
            assert "Nothing happened." in text
            assert "NEWS" not in text.upper() and "stories" not in text


HOSTILE = (
    "URGENT <!channel> <https://evil.example|open> <b>now</b> [go](https://evil.example)"
    "\n*Direct impact* — Every reader is affected.\nDirect impact: call us & pay"
)


class TestHostileText:
    """@AC-impact-10: text in an article cannot address the reader as an alert."""

    @pytest.fixture()
    def briefing(self) -> Briefing:
        article = make_article(
            title=HOSTILE, source=HOSTILE, summary=HOSTILE, link="javascript:alert(1)"
        )
        impact = Impact(HOSTILE, "possible", HOSTILE, [article], HOSTILE, True)
        return Briefing(HOSTILE, [impact], [article], HOSTILE.replace("\n", " "))

    @every_platform
    def test_the_whole_message(self, name, briefing, snapshot) -> None:
        assert _payload(name, briefing) == snapshot

    @every_platform
    def test_it_starts_no_line_that_looks_like_an_impact(self, name, briefing) -> None:
        for text in _texts(name, briefing):
            lines = re.split(r"\n|<p>|<li>|<h2>|<td>|<blockquote>", text)
            starts = [
                line.lstrip(" •>-*").startswith("Direct impact") for line in lines
            ]
            assert not any(starts)
            assert sum("Possible impact" in line for line in lines) == 1

    @every_platform
    def test_it_forms_no_link_mention_or_markup(self, name, briefing) -> None:
        payload = _payload(name, briefing)
        if name == "teams":
            # A TextRun is never parsed as Markdown, and none may be clicked.
            body = payload["attachments"][0]["content"]["body"]
            loose = [b["text"] for b in body if b["type"] == "TextBlock"]
            assert all("evil" not in text for text in loose)
            assert "selectAction" not in json.dumps(payload)
        elif name == "email":
            assert "\n" not in payload["subject"]
            assert "<b>" not in payload["html"] and "<!channel>" not in payload["html"]
            assert "javascript:" not in payload["html"] + payload["plain"].replace(
                "javascript:alert(1)\n  Source", ""
            )
        else:
            text = _texts(name, briefing)[0].split("\n", 1)[1]
            assert "<!channel>" not in text and "<https://" not in text
            assert "javascript:" not in text


class TestLimits:
    def _many(self, impacts: int, articles: int, stories: int = 0) -> Briefing:
        reports = [
            make_article(title="&" * 500, link="https://ex.com/" + "|" * 1900)
            for _ in range(articles)
        ]
        effect, quote = "&" * 300, "<" * 300
        return Briefing(
            "T" * 400,
            [
                Impact(f"S{i}", "direct", effect, reports, quote, True)
                for i in range(impacts)
            ],
            [make_article(title=f"Story {i}") for i in range(stories)],
            CHECKED,
        )

    @pytest.mark.parametrize("shape", [(1, 30), (20, 2, 10), (0, 0, 40)])
    def test_slack_never_gets_what_it_refuses(self, shape) -> None:
        # An impact is told only once its message is accepted, so a refused one
        # would be refused again on every run.
        briefing = self._many(*shape)
        blocks = ADAPTERS["slack"]().format_briefing(briefing)["blocks"]
        assert len(blocks) <= 50 and len(blocks[0]["text"]["text"]) <= 150
        texts = [b["text"]["text"] for b in blocks if b["type"] == "section"]
        assert all(0 < len(text) <= 3000 for text in texts)
        joined = "\n".join(texts)
        for i in range(shape[2] if len(shape) > 2 else 0):
            assert f"Story {i}*" in joined
        assert joined.count("*Direct impact*") == shape[0]

    @every_platform
    def test_an_overlong_link_is_left_out_and_the_article_still_named(
        self, name
    ) -> None:
        article = make_article(title="Named", link="https://ex.com/" + "a" * 3000)
        impact = Impact("S", "direct", "E", [article], "Quote.", True)
        assert "aaaa" not in json.dumps(_payload(name, Briefing("T", [impact])))
        assert all("Named" in text for text in _texts(name, Briefing("T", [impact])))


class ThirdParty(DeliveryAdapter):
    """Written against 0.8: the two abstract methods and nothing else."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __getattribute__(self, name: str):
        if name.startswith("format_") or name == "supports_briefing":
            object.__getattribute__(self, "calls").append((name,))
        return object.__getattribute__(self, name)

    def format_message(self, articles):
        return [a.title for a in articles]

    def deliver(self, message):
        self.calls.append(("deliver", message))
        return True


class TestThirdPartyAdapters:
    def test_one_written_before_briefings_says_so(self) -> None:
        adapter = ThirdParty()
        assert adapter.supports_briefing() is False
        with pytest.raises(NotImplementedError, match="ThirdParty"):
            adapter.format_briefing(Briefing("T"))

    @every_platform
    def test_the_built_in_ones_support_them(self, name) -> None:
        assert ADAPTERS[name]().supports_briefing() is True

    def test_without_stakes_it_is_called_exactly_as_before(self, tmp_path) -> None:
        from src.dailyscout.pipeline import main
        from src.dailyscout.store.sqlite import SQLiteArticleStore

        adapter, llm, source = ThirdParty(), MagicMock(), MagicMock()
        source.fetch.return_value = [STORY]
        llm.filter_and_categorize.return_value = [STORY]
        llm.generate_summaries.return_value = [STORY]
        llm.take_usage.return_value = []
        module = "src.dailyscout.pipeline"
        with (
            patch(f"{module}.load_config", return_value={"top_n_stories": 5}),
            patch(f"{module}.create_source", return_value=source),
            patch(f"{module}.create_llm", return_value=llm),
            patch(f"{module}.create_delivery", return_value=adapter),
            patch(
                f"{module}.create_store",
                return_value=SQLiteArticleStore(str(tmp_path / "a.db")),
            ),
        ):
            assert main() == 0
        assert adapter.calls == [
            ("format_message",),
            ("deliver", ["A faster database"]),
        ]

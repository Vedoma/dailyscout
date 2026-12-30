# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""What strangers and models send, at random: nothing breaks and nothing gets through.

Feeds, pages and a model's answers are untrusted (ADR-0019). The other tests pin known
cases; these state what must hold for any input, and Hypothesis looks for one that breaks
it. The inputs are the same in every run, so a pull request never fails by chance. To
search new ones, and many more:

    HYPOTHESIS_PROFILE=deep uv run pytest tests/test_random_input.py
"""

import json
import os
import re
from html import escape
from html.parser import HTMLParser
from unittest.mock import patch

import feedparser
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from src.dailyscout.delivery.email import EmailAdapter
from src.dailyscout.delivery.googlechat import GoogleChatAdapter
from src.dailyscout.delivery.slack import SlackAdapter
from src.dailyscout.delivery.teams import TeamsAdapter
from src.dailyscout.discover import DiscoverError, discover, x_handle
from src.dailyscout.helpers import html_to_text, strip_html
from src.dailyscout.kb.areas import AREAS
from src.dailyscout.llm import _answer, _extract, _impact, _plan, _shared
from src.dailyscout.models import NewsArticle, Stake
from src.dailyscout.safe_text import (
    chat_link,
    chat_text,
    is_web_link,
    markdown_link,
    markdown_text,
    plain,
    slack_link,
    slack_text,
)
from src.dailyscout.sources.rss import _fetch_articles
from src.dailyscout.video import is_youtube_video

settings.register_profile(
    "ci", derandomize=True, max_examples=200, deadline=None, database=None
)
settings.register_profile(
    "deep",
    max_examples=20_000,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))

#: Pieces that mean something to one of the formats, mixed with any text at all.
PIECES = st.sampled_from(
    "< > & | [ ] ( ) ! * _ ` ~ \\ # @ : / // \" ' - = % ? \n \r \t \x00 \x1b[2J \x9b "
    "&lt; &gt; &amp; &#60; <a <b> </a> <script> </script> <style> <!-- --> <! <![ <![x[ "
    "<![CDATA[ ]]> <? ?> <article </article> </sentence> <!channel> <@U1> <users/all> "
    "http:// https:// http://[ ::1] ]/ javascript: data: evil.example youtube.com "
    "user@ :99999 xn-- ℀ ‮   ﻿ ퟿ é 漢 “ ” ’ – —".split(" ")
)
TEXT = st.lists(PIECES | st.text(max_size=6) | st.just(" "), max_size=14).map("".join)
LINK = st.one_of(
    TEXT,
    st.tuples(st.sampled_from(["http://", "https://", "HTTP://", "//"]), TEXT).map("".join),
)
#: Anything JSON can hold, as a model's answer may.
JSON = st.recursive(
    st.none() | st.booleans() | st.integers() | st.floats() | TEXT,
    lambda x: st.lists(x, max_size=4) | st.dictionaries(TEXT, x, max_size=4),
    max_leaves=12,
)
NUMBER = st.integers(-2, 5) | st.floats() | JSON


def answers(**fields) -> st.SearchStrategy:
    """An object with these fields, each as asked for or anything at all, or missing."""
    return st.fixed_dictionaries({}, optional={k: v | JSON for k, v in fields.items()})


def several(entry: st.SearchStrategy) -> st.SearchStrategy:
    return st.lists(entry | JSON, max_size=5)


@st.composite
def articles(draw, count: int = 3) -> list[NewsArticle]:
    return [
        NewsArticle(
            title=draw(TEXT),
            link=draw(LINK),
            description=draw(TEXT),
            published="2026-12-30",
            source=draw(TEXT),
            region="Global",
            relevance_score=9,
            category=draw(st.sampled_from(["Tech", "Business", "Other"]) | TEXT),
            summary=draw(TEXT),
            text=draw(TEXT | st.none()),
        )
        for _ in range(count)
    ]


STAKES = [Stake("One", "about one"), Stake("Two", "about two")]


class TestText:
    @given(TEXT)
    def test_html_becomes_text_whatever_it_is(self, text) -> None:
        assert isinstance(strip_html(text), str)
        assert isinstance(html_to_text(text), str)

    @given(st.lists(st.sampled_from("abc 123".split()), min_size=1), TEXT)
    def test_broken_markup_does_not_hide_the_text_before_it(self, words, junk) -> None:
        sentence = " ".join(words)
        assert html_to_text(f"<p>{sentence}</p>{junk}").startswith(sentence)

    @given(TEXT)
    def test_plain_text_cannot_steer_a_terminal(self, text) -> None:
        shown = plain(text)
        assert not re.search(r"[\x00-\x1f\x7f-\x9f]", shown)

    @given(TEXT)
    def test_slack_and_chat_text_opens_no_link_or_mention(self, text) -> None:
        shown = slack_text(text)
        assert not set(shown) & set("<>")
        # Nothing is lost: undoing Slack's three escapes gives the text back.
        shown = shown.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
        assert shown == text
        assert not set(chat_text(text)) & set("<>")

    @given(LINK)
    def test_a_link_cannot_end_its_markup(self, link) -> None:
        assert not set(slack_link(link) + chat_link(link)) & set("|<> ")
        assert not set(markdown_link(link)) & set("()<> \n")

    @given(TEXT)
    def test_markdown_text_is_one_line_without_live_markup(self, text) -> None:
        shown = markdown_text(text)
        assert len(shown.splitlines()) <= 1
        assert not set(shown) & set("<>")
        assert not re.search(r"(?<!\\)(?:\\\\)*[\[\]`*_~|!]", shown)


def _opens_the_web(href: str) -> bool:
    """Whether a browser would open *href* over http(s), or nowhere.

    Like ``urlsplit``, browsers drop control characters and spaces before an address,
    and tabs and line breaks anywhere in it (WHATWG URL, basic URL parser).
    """
    address = re.sub(r"[\t\n\r]", "", href.lstrip("".join(map(chr, range(33)))))
    return href == "#" or address.lower().startswith(("http:", "https:"))


class TestLinks:
    @given(LINK)
    def test_any_link_can_be_asked_about(self, link) -> None:
        assert is_web_link(link) in (True, False)
        assert is_youtube_video(link) in (True, False)
        handle = x_handle(link)
        assert handle is None or re.fullmatch(r"\w+", handle)

    @given(LINK)
    def test_only_a_web_address_becomes_an_address_in_a_mail(self, link) -> None:
        assert _opens_the_web(EmailAdapter._safe_href(link))

    @given(TEXT, st.sampled_from(["javascript", "data", "vbscript", "file"]), st.data())
    def test_a_script_is_never_a_link_however_it_is_disguised(self, rest, scheme, data) -> None:
        ignored = st.text(st.sampled_from("\x00\x01 \t\n\r\x1f"), max_size=3)
        cut = data.draw(st.integers(0, len(scheme)))
        middle = data.draw(st.text(st.sampled_from("\t\n\r"), max_size=2))
        link = f"{data.draw(ignored)}{scheme[:cut]}{middle}{scheme[cut:]}:{rest}"
        assert EmailAdapter._safe_href(link) == "#" and not is_web_link(link)


class _Tags(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.seen: set[str] = set()
        self.links: list[str] = []

    def handle_starttag(self, tag, attrs) -> None:
        self.seen |= {tag, *(f"{tag} {name}" for name, _ in attrs)}
        self.links += [value or "" for name, value in attrs if name == "href"]


def _mail(content: list[NewsArticle]) -> _Tags:
    page = _Tags()
    page.feed(EmailAdapter._html(content, content, content, "T"))
    return page


#: The tags and attributes of a mail about nothing special.
OUR_OWN = _mail([NewsArticle("T", "https://e.com", "D", "", "S", "G", summary="S")]).seen


class TestDigests:
    @given(articles())
    def test_every_platform_can_send_whatever_a_feed_holds(self, given_articles) -> None:
        for adapter in (SlackAdapter, TeamsAdapter, GoogleChatAdapter):
            message = adapter("https://hook.invalid").format_message(given_articles)
            assert json.dumps(message)
        assert EmailAdapter._plain_text(given_articles, [], [], "T")

    @given(articles())
    def test_a_mail_holds_only_our_own_tags(self, given_articles) -> None:
        page = _mail(given_articles)
        assert page.seen <= OUR_OWN
        assert all(_opens_the_web(link) for link in page.links)


class TestFeedsAndPages:
    @given(st.lists(st.tuples(TEXT, LINK, TEXT, TEXT), max_size=3))
    def test_no_item_costs_the_feed_its_others(self, odd) -> None:
        def item(title, link, description, content) -> str:
            fields = {"title": title, "link": link, "description": description}
            body = "".join(f"<{k}>{escape(_xml(v))}</{k}>" for k, v in fields.items())
            return f"<item>{body}<content:encoded>{escape(_xml(content))}</content:encoded></item>"

        items = [item(*x) for x in odd] + [item("Good", "https://e.com/good", "D", "C")]
        feed = feedparser.parse(
            '<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/">'
            f"<channel><title>T</title>{''.join(items)}</channel></rss>".encode(),
            response_headers={"content-location": "https://e.com/feed"},
        )
        with patch("src.dailyscout.sources.rss._parse_feed", return_value=feed):
            found = _fetch_articles({"EMEA": [{"name": "F", "url": "u"}]}, 24, 10)
        assert any(a.link == "https://e.com/good" for a in found) or "Good" in str(odd)

    @given(TEXT, LINK)
    def test_discover_finds_feeds_or_says_that_there_is_none(self, junk, link) -> None:
        page = f'{junk}<link rel="alternate" type="application/rss+xml" href="{link}">'
        answer = (page.encode("utf-8", "replace"), "text/html", "https://e.com/")
        with patch("src.dailyscout.discover._download", return_value=answer):
            try:
                assert all(is_web_link(e["url"]) for e in discover("https://e.com"))
            except DiscoverError as error:
                assert "announces no" in str(error)


def _xml(text: str) -> str:
    """*text* without what XML cannot hold at all, not even escaped."""
    return re.sub(r"[^\t\n\r\x20-\ud7ff\ue000-\ufffd]", "", text)


class TestPrompts:
    @given(articles())
    def test_an_article_cannot_forge_another(self, given_articles) -> None:
        for prompt in (
            _answer.format_articles(given_articles),
            _shared.format_articles_for_filtering(given_articles),
            _shared.format_articles_for_summarizing(given_articles),
            _extract.format_articles_for_extraction(given_articles),
        ):
            assert re.findall(r'<article number="(\d+)">', prompt) == ["1", "2", "3"]
            assert prompt.count("</article>") == prompt.count("<article") == 3


class TestAnswers:
    """Whatever a model returns is used within its bounds, or not at all."""

    @given(
        articles(),
        several(answers(article_number=NUMBER, score=NUMBER, category=TEXT, stakes=several(NUMBER))),
    )
    def test_scores(self, batch, results) -> None:
        kept = _shared.apply_scores_to_batch(batch, results, 5, STAKES)
        assert len({id(a) for a in kept}) == len(kept)
        for article in kept:
            assert article.relevance_score in range(5, 11)
            assert set(article.stakes) <= {"One", "Two"}

    @given(articles(), several(answers(article_number=NUMBER, summary=TEXT)))
    def test_summaries(self, batch, results) -> None:
        _shared.apply_summaries(batch, results)
        assert all(isinstance(a.summary, str) for a in batch)

    @given(
        articles(),
        JSON
        | several(
            answers(
                article_number=NUMBER,
                organisations=several(answers(name=TEXT, statement=TEXT)),
                topics=several(answers(name=TEXT, statement=TEXT)),
                places=several(answers(name=TEXT, statement=TEXT)),
                themes=several(TEXT),
            )
        ),
    )
    def test_mentions(self, batch, results) -> None:
        found = _extract.apply_mentions(batch, results, ["wanted"])
        assert [m.article for m in found] == batch
        for mentions in found:
            assert set(mentions.themes) <= {"wanted"}
            for one in [*mentions.organisations, *mentions.topics, *mentions.places]:
                assert 0 < len(one.name) <= 80 and 0 < len(one.statement) <= 300

    @given(
        JSON
        | answers(
            terms=several(TEXT),
            areas=several(st.sampled_from(AREAS)),
            focus_area=st.sampled_from(AREAS),
            since_days=NUMBER,
            wants_suggestions=st.booleans(),
        )
    )
    def test_a_plan(self, raw) -> None:
        plan = _plan.apply_plan(raw)
        assert len(plan.terms) <= _plan.MAX_TERMS
        assert set(plan.areas) <= set(AREAS) and plan.focus_area in (None, *AREAS)
        assert plan.since_days is None or 1 <= plan.since_days <= _plan.MAX_DAYS

    @given(
        articles(),
        JSON
        | answers(
            answerable=st.booleans(),
            sections=several(
                answers(
                    heading=TEXT, sentences=several(answers(text=TEXT, articles=several(NUMBER)))
                )
            ),
            suggestions=several(answers(text=TEXT, articles=several(NUMBER))),
        ),
    )
    def test_an_answer_cites_only_what_it_was_given(self, given_articles, raw) -> None:
        answer = _answer.apply_answer(given_articles, raw)
        for sentence in [*answer.sentences, *answer.suggestions]:
            assert 0 < len(sentence.text) <= _answer.MAX_SENTENCE
            assert sentence.articles and set(sentence.articles) <= {1, 2, 3}

    @given(
        articles(),
        answers(
            impacts=several(
                answers(
                    stake=NUMBER,
                    level=st.sampled_from(["direct", "possible"]),
                    effect=TEXT,
                    articles=several(NUMBER),
                    quote=TEXT,
                    repeats=NUMBER,
                )
            ),
            set_aside=several(answers(article=NUMBER, reason=TEXT)),
        ),
    )
    def test_an_impact_quotes_only_what_an_article_says(self, batch, raw) -> None:
        for impact in _impact.apply_impacts(batch, raw, STAKES, []):
            assert impact.articles and impact.level in ("direct", "possible", "none")
            if impact.confirmed:
                source = impact.articles[0]
                fields = (source.title, source.description, source.text or "")
                assert any(impact.quote in " ".join(f.split()) for f in fields)

    @given(st.lists(st.sampled_from("the rule applies from “1 May” – not before".split()), min_size=8))
    def test_a_copied_quote_is_found_however_it_is_typed(self, words) -> None:
        passage = " ".join(words)
        article = NewsArticle("T", "l", f"Before. {passage} After.", "", "S", "G")
        typed = passage.upper().replace("“", '"').replace("”", '"').replace("–", "-")
        assert _impact.find_quote(typed.replace(" ", "\n "), article)

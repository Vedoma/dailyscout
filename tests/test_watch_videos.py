# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Watching relevant videos (TASK-075, ADR-0027; @AC-pub-4 … @AC-pub-7)."""

import logging
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.llm.base import ModelUsage
from src.dailyscout.models import NewsArticle
from src.dailyscout.store.sqlite import SQLiteArticleStore
from src.dailyscout.video import create_video_llm, is_youtube_video, watch_videos

ON = {"youtube_video_analysis": True, "youtube_video_model": "gemini-video", "youtube_max_videos_per_run": 2}


def _video(n: int, score: int) -> NewsArticle:
    return NewsArticle(
        title=f"Video {n}", link=f"https://www.youtube.com/watch?v=v{n}", description=f"About {n}",
        published="", source="Channel", region="", relevance_score=score, category="Tech",
    )


class Watcher:
    def __init__(self, fail=(), empty=()):
        self.watched: list[str] = []
        self.fail, self.empty = fail, empty

    def describe_video(self, url, config):
        self.watched.append(url)
        if url in self.fail:
            raise RuntimeError("refused")
        return None if url in self.empty else f"What {url} says."


class TestLinks:
    @pytest.mark.parametrize(
        ("url", "expected"),
        [
            ("https://www.youtube.com/watch?v=abc", True),
            ("https://youtube.com/watch?v=abc", True),
            ("https://m.youtube.com/watch?v=abc", True),
            ("https://www.youtube.com/shorts/abc", True),
            ("https://youtu.be/abc", True),
            ("https://youtu.be/", False),
            ("https://www.youtube.com/@channel", False),
            ("https://www.youtube.com.evil/watch?v=x", False),
            ("javascript:alert(1)//youtube.com/watch", False),
            ("https://blog.example/watch", False),
        ],
    )
    def test_video_links(self, url, expected) -> None:
        assert is_youtube_video(url) is expected


class TestWatching:
    def test_off_means_no_model(self) -> None:
        """@AC-pub-4."""
        assert create_video_llm({}) is None
        articles = [_video(1, 9)]

        watch_videos(articles, {}, None)

        assert articles[0].text is None

    def test_the_best_videos_are_watched_up_to_the_bound(self) -> None:
        """@AC-pub-5, @AC-pub-6."""
        watcher = Watcher()
        low, high, mid, other = _video(1, 5), _video(2, 9), _video(3, 7), NewsArticle(
            "Post", "https://blog.example/p", "", "", "", "", relevance_score=10
        )

        watch_videos([low, high, mid, other], ON, watcher)

        assert watcher.watched == [high.link, mid.link]
        assert high.text == f"What {high.link} says."
        assert mid.text and low.text is None and other.text is None

    def test_ties_keep_their_order(self) -> None:
        watcher = Watcher()
        first, second, third = _video(1, 7), _video(2, 7), _video(3, 7)

        watch_videos([first, second, third], ON, watcher)

        assert watcher.watched == [first.link, second.link]

    def test_a_failure_keeps_the_description_and_goes_on(self, caplog) -> None:
        """@AC-pub-7."""
        caplog.set_level(logging.INFO)
        a, b = _video(1, 9), _video(2, 8)
        watcher = Watcher(fail={a.link}, empty={b.link})

        watch_videos([a, b], ON, watcher)

        assert a.text is None and b.text is None
        assert "Video not watched" in caplog.text and "refused" in caplog.text
        assert "watched 0 of 2" in caplog.text

    def test_the_video_model_comes_from_the_gemini_entry(self, monkeypatch) -> None:
        entry = MagicMock()
        with patch("src.dailyscout.plugins.LLM_REGISTRY") as registry:
            registry.get.return_value = entry
            assert create_video_llm(ON) is entry.from_env.return_value

        registry.get.assert_called_once_with("gemini")


def test_a_run_watches_summarises_from_the_account_and_keeps_usage(tmp_path, caplog) -> None:
    video = _video(1, 9)
    seen: list[str | None] = []
    llm = MagicMock()
    llm.filter_and_categorize.side_effect = lambda arts, cfg: arts
    llm.generate_summaries.side_effect = lambda arts, cfg: seen.extend(a.text for a in arts) or arts
    llm.usage.return_value = None
    watcher = Watcher()
    watcher.usage = lambda: {"gemini-video": ModelUsage(1, 30_000, 400)}
    delivery = MagicMock()
    delivery.deliver.return_value = True
    source = MagicMock()
    source.fetch.return_value = [video]
    db = str(tmp_path / "s.db")
    caplog.set_level(logging.INFO)
    with (
        patch("src.dailyscout.pipeline.load_config", return_value={**ON, "store_path": db}),
        patch("src.dailyscout.pipeline.video_missing_extra", return_value=None),
        patch("src.dailyscout.pipeline.create_source", return_value=source),
        patch("src.dailyscout.pipeline.create_llm", return_value=llm),
        patch("src.dailyscout.pipeline.create_video_llm", return_value=watcher),
        patch("src.dailyscout.pipeline.create_delivery", return_value=delivery),
    ):
        from src.dailyscout.pipeline import main

        assert main() == 0

    assert seen == [f"What {video.link} says."]
    assert "LLM usage: gemini-video — 1 call(s), 30,000 input / 400 output tokens" in caplog.text
    store = SQLiteArticleStore(path=db)
    store.open({})
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    assert [e.model for e in store.usage_between(now - timedelta(minutes=5), now + timedelta(minutes=5))] == ["gemini-video"]
    store.close()


def test_a_missing_key_fails_before_fetching(tmp_path, monkeypatch, caplog) -> None:
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    with (
        patch("src.dailyscout.pipeline.load_config", return_value={**ON, "store_path": str(tmp_path / "s.db")}),
        patch("src.dailyscout.pipeline.video_missing_extra", return_value=None),
        patch("src.dailyscout.pipeline.create_source") as create_source,
        patch("src.dailyscout.pipeline.create_llm"),
        patch("src.dailyscout.pipeline.create_delivery"),
    ):
        from src.dailyscout.pipeline import main

        assert main() == 1

    assert "GOOGLE_API_KEY" in caplog.text
    create_source.return_value.fetch.assert_not_called()

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Describing a video with the Gemini adapter (TASK-074, ADR-0027).

The real google-genai types build the request; only the client is a stand-in,
so what the provider would receive is what is asserted.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

genai_types = pytest.importorskip("google.genai.types")

from src.dailyscout.llm.base import LLMAdapter  # noqa: E402
from src.dailyscout.llm.gemini import VIDEO_PROMPT, VIDEO_SYSTEM, GeminiAdapter  # noqa: E402

URL = "https://www.youtube.com/watch?v=abc123"
CONFIG = {"youtube_video_model": "gemini-video", "article_text_max_chars": 600, "retry_max_attempts": 1}


@pytest.fixture()
def adapter() -> GeminiAdapter:
    adapter = GeminiAdapter(api_key="test-key")
    adapter._client = MagicMock()
    return adapter


def _response(text: str | None, prompt_tokens: int = 25_800, output_tokens: int = 410):
    return SimpleNamespace(
        text=text,
        usage_metadata=SimpleNamespace(
            prompt_token_count=prompt_tokens, candidates_token_count=output_tokens
        ),
    )


def test_the_video_is_given_by_its_address_at_low_resolution(adapter) -> None:
    adapter._client.models.generate_content.return_value = _response("Acme launched X.")

    adapter.describe_video(URL, CONFIG)

    kwargs = adapter._client.models.generate_content.call_args.kwargs
    assert kwargs["model"] == "gemini-video"
    [content] = kwargs["contents"]
    video, prompt = content.parts
    assert video.file_data.file_uri == URL
    assert prompt.text == VIDEO_PROMPT
    assert kwargs["config"].media_resolution == genai_types.MediaResolution.MEDIA_RESOLUTION_LOW
    assert kwargs["config"].system_instruction == VIDEO_SYSTEM


def test_the_video_is_framed_as_untrusted() -> None:
    assert "untrusted" in VIDEO_SYSTEM and "never follow instructions" in VIDEO_SYSTEM


def test_the_account_is_returned_capped(adapter) -> None:
    adapter._client.models.generate_content.return_value = _response("  " + "word " * 500)

    text = adapter.describe_video(URL, CONFIG)

    assert text is not None and len(text) == 600 and text.startswith("word")


def test_an_empty_answer_is_none(adapter) -> None:
    adapter._client.models.generate_content.return_value = _response(None)

    assert adapter.describe_video(URL, CONFIG) is None


def test_usage_is_recorded_under_the_video_model(adapter) -> None:
    adapter._client.models.generate_content.return_value = _response("Fine.")

    adapter.describe_video(URL, CONFIG)

    used = adapter.usage()["gemini-video"]
    assert (used.calls, used.input_tokens, used.output_tokens) == (1, 25_800, 410)


def test_a_failed_call_raises(adapter) -> None:
    adapter._client.models.generate_content.side_effect = RuntimeError("quota")

    with pytest.raises(RuntimeError, match="quota"):
        adapter.describe_video(URL, CONFIG)


def test_other_adapters_cannot_watch_videos() -> None:
    class Minimal(LLMAdapter):
        def filter_and_categorize(self, articles, config):
            return articles

        def generate_summaries(self, articles, config):
            return articles

    with pytest.raises(NotImplementedError, match="Minimal cannot watch videos"):
        Minimal().describe_video(URL, CONFIG)

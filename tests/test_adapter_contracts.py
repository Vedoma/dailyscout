# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Contract tests verifying all adapters implement their base class correctly.

These tests ensure that every concrete adapter:
- Is a subclass of its ABC
- Implements all required abstract methods with correct signatures
"""

import inspect
import sys
from email.mime.multipart import MIMEMultipart
from importlib import reload
from unittest.mock import MagicMock, patch

import pytest

from src.dailyscout.delivery.base import DeliveryAdapter
from src.dailyscout.delivery.email import EmailAdapter
from src.dailyscout.delivery.googlechat import GoogleChatAdapter
from src.dailyscout.delivery.slack import SlackAdapter
from src.dailyscout.delivery.teams import TeamsAdapter
from src.dailyscout.llm.base import LLMAdapter
from src.dailyscout.models import NewsArticle
from src.dailyscout.sources.base import SourceAdapter
from src.dailyscout.sources.rss import RSSSource


def _make_article(**kwargs) -> NewsArticle:
    defaults = {
        "title": "Contract Test Article",
        "link": "https://example.com/contract",
        "description": "A contract test article.",
        "published": "2026-01-01",
        "source": "TestSource",
        "region": "US/NORAM",
        "relevance_score": 8,
        "category": "Tech",
        "summary": "Summary for contract test.",
    }
    return NewsArticle(**{**defaults, **kwargs})


# ---------------------------------------------------------------------------
# DeliveryAdapter contracts
# ---------------------------------------------------------------------------

DELIVERY_ADAPTERS = [
    pytest.param(SlackAdapter, {"webhook_url": "https://hooks.slack.com/test"}, id="Slack"),
    pytest.param(TeamsAdapter, {"webhook_url": "https://teams.webhook.test"}, id="Teams"),
    pytest.param(GoogleChatAdapter, {"webhook_url": "https://chat.google.test"}, id="GoogleChat"),
    pytest.param(
        EmailAdapter,
        {
            "smtp_host": "smtp.test",
            "smtp_port": 587,
            "username": "user",
            "password": "pass",
            "from_addr": "test@test.com",
            "to_addrs": ["dest@test.com"],
        },
        id="Email",
    ),
]


class TestDeliveryAdapterContracts:
    """Every DeliveryAdapter subclass must implement format_message and deliver."""

    @pytest.mark.parametrize("cls, init_kwargs", DELIVERY_ADAPTERS)
    def test_is_subclass_of_delivery_adapter(self, cls, init_kwargs):
        assert issubclass(cls, DeliveryAdapter)

    @pytest.mark.parametrize("cls, init_kwargs", DELIVERY_ADAPTERS)
    def test_format_message_exists_with_correct_signature(self, cls, init_kwargs):
        sig = inspect.signature(cls.format_message)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "articles" in params

    @pytest.mark.parametrize("cls, init_kwargs", DELIVERY_ADAPTERS)
    def test_deliver_exists_with_correct_signature(self, cls, init_kwargs):
        sig = inspect.signature(cls.deliver)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "message" in params

    @pytest.mark.parametrize("cls, init_kwargs", DELIVERY_ADAPTERS)
    def test_format_message_returns_non_none(self, cls, init_kwargs):
        adapter = cls(**init_kwargs)
        articles = [_make_article(), _make_article(category="Business")]
        result = adapter.format_message(articles)
        assert result is not None

    @pytest.mark.parametrize("cls, init_kwargs", DELIVERY_ADAPTERS)
    @pytest.mark.parametrize("category", ["Tech", "Business", "Science", "", None])
    def test_every_delivered_article_is_rendered(self, cls, init_kwargs, category):
        # Whatever is passed to format_message is delivered and then recorded
        # as delivered, so an article missing from the message is lost for good.
        adapter = cls(**init_kwargs)
        article = _make_article(title="Must Appear", category=category)
        message = adapter.format_message([article])
        if isinstance(message, MIMEMultipart):
            parts = [
                part.get_payload(decode=True).decode()
                for part in message.walk()
                if part.get_content_maintype() != "multipart"
            ]
        else:
            parts = [str(message)]
        assert parts
        for rendered in parts:
            assert "Must Appear" in rendered

    @pytest.mark.parametrize("cls, init_kwargs", DELIVERY_ADAPTERS)
    def test_deliver_returns_bool(self, cls, init_kwargs):
        adapter = cls(**init_kwargs)
        message = adapter.format_message([_make_article()])
        with patch("requests.post", return_value=MagicMock(status_code=200)):
            with patch("smtplib.SMTP") as mock_smtp:
                mock_server = MagicMock()
                mock_smtp.return_value.__enter__ = MagicMock(return_value=mock_server)
                mock_smtp.return_value.__exit__ = MagicMock(return_value=False)
                result = adapter.deliver(message)
        assert isinstance(result, bool)


# ---------------------------------------------------------------------------
# LLMAdapter contracts
# ---------------------------------------------------------------------------


def _load_llm_adapter(module_path, class_name, init_kwargs):
    """Import an LLM adapter class with its SDK dependency mocked."""
    # Each LLM adapter guards its SDK import; we mock the SDK module.
    sdk_mocks = {
        "ClaudeAdapter": {"anthropic": MagicMock()},
        "OpenAIAdapter": {"openai": MagicMock()},
        "GeminiAdapter": {
            "google": MagicMock(),
            "google.genai": MagicMock(),
            "google.genai.types": MagicMock(),
        },
        "LiteLLMAdapter": {"litellm": MagicMock()},
    }
    mocks = sdk_mocks[class_name]
    with patch.dict(sys.modules, mocks):
        import importlib

        mod = importlib.import_module(module_path)
        reload(mod)
        cls = getattr(mod, class_name)
        adapter = cls(**init_kwargs)
    adapter._client = MagicMock()
    return cls, adapter


LLM_ADAPTERS = [
    pytest.param("src.dailyscout.llm.claude", "ClaudeAdapter", {"api_key": "test"}, id="Claude"),
    pytest.param("src.dailyscout.llm.openai", "OpenAIAdapter", {"api_key": "test"}, id="OpenAI"),
    pytest.param("src.dailyscout.llm.gemini", "GeminiAdapter", {"api_key": "test"}, id="Gemini"),
    pytest.param("src.dailyscout.llm.litellm", "LiteLLMAdapter", {}, id="LiteLLM"),
]


class TestLLMAdapterContracts:
    """Every LLMAdapter subclass must implement filter_and_categorize and generate_summaries."""

    @pytest.mark.parametrize("module_path, class_name, init_kwargs", LLM_ADAPTERS)
    def test_is_subclass_of_llm_adapter(self, module_path, class_name, init_kwargs):
        cls, _ = _load_llm_adapter(module_path, class_name, init_kwargs)
        assert issubclass(cls, LLMAdapter)

    @pytest.mark.parametrize("module_path, class_name, init_kwargs", LLM_ADAPTERS)
    def test_filter_and_categorize_signature(self, module_path, class_name, init_kwargs):
        cls, _ = _load_llm_adapter(module_path, class_name, init_kwargs)
        sig = inspect.signature(cls.filter_and_categorize)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "articles" in params
        assert "config" in params

    @pytest.mark.parametrize("module_path, class_name, init_kwargs", LLM_ADAPTERS)
    def test_generate_summaries_signature(self, module_path, class_name, init_kwargs):
        cls, _ = _load_llm_adapter(module_path, class_name, init_kwargs)
        sig = inspect.signature(cls.generate_summaries)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "articles" in params
        assert "config" in params


# ---------------------------------------------------------------------------
# SourceAdapter contracts
# ---------------------------------------------------------------------------


class TestSourceAdapterContracts:
    """Every SourceAdapter subclass must implement fetch."""

    def test_rss_source_is_subclass_of_source_adapter(self):
        assert issubclass(RSSSource, SourceAdapter)

    def test_fetch_signature(self):
        sig = inspect.signature(RSSSource.fetch)
        params = list(sig.parameters.keys())
        assert "self" in params
        assert "config" in params

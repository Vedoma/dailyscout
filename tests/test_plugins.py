# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for the adapter registry (ADR-0010, TASK-001)."""

import pathlib
import subprocess
import sys
import textwrap
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from src.dailyscout.plugins import (
    DELIVERY_REGISTRY,
    LLM_REGISTRY,
    SOURCE_REGISTRY,
    AdapterConflictError,
    AdapterNotFoundError,
    Registry,
)


class _Dummy:
    """Stand-in adapter class."""


class _FakeEntryPoint:
    """Minimal importlib.metadata.EntryPoint stand-in."""

    def __init__(self, name: str, value: str, loads: object = None, boom: bool = False):
        self.name = name
        self.value = value
        self._loads = loads
        self._boom = boom

    def load(self) -> object:
        if self._boom:
            raise ImportError("plugin is broken")
        return self._loads


def _registry() -> Registry:
    return Registry("test", "dailyscout.test")


class TestLazyRegistration:
    def test_lazy_target_is_not_imported_until_selected(self) -> None:
        """The constraint the whole design exists for.

        ADR-0002's eager decorator registry required importing every adapter
        module at startup, which would import the optional OpenAI, Gemini and
        LiteLLM SDKs unconditionally and break installs without extras.

        Asserted in a *subprocess*: within one pytest process another test may
        already have imported these modules, so an in-process check on
        ``sys.modules`` would pass whether or not the registry is lazy.
        """
        probe = textwrap.dedent(
            """
            import sys
            from dailyscout.plugins import LLM_REGISTRY

            before = [m for m in ("dailyscout.llm.openai", "dailyscout.llm.gemini",
                                  "dailyscout.llm.litellm", "dailyscout.llm.claude")
                      if m in sys.modules]

            LLM_REGISTRY.get("claude")

            after = [m for m in ("dailyscout.llm.openai", "dailyscout.llm.gemini",
                                 "dailyscout.llm.litellm")
                     if m in sys.modules]
            claude_loaded = "dailyscout.llm.claude" in sys.modules
            print(f"{before}|{after}|{claude_loaded}")
            """
        )
        result = subprocess.run(
            [sys.executable, "-c", probe],
            capture_output=True,
            text=True,
            cwd=pathlib.Path(__file__).resolve().parents[1],
        )
        assert result.returncode == 0, result.stderr

        before, after, claude_loaded = result.stdout.strip().split("|")
        assert before == "[]", f"importing the registry pre-imported adapters: {before}"
        assert after == "[]", f"resolving 'claude' imported unselected adapters: {after}"
        assert claude_loaded == "True", "resolving 'claude' did not import its module"

    def test_resolution_is_cached(self) -> None:
        reg = _registry()
        reg.register_lazy("enc", "json.encoder:JSONEncoder")

        first = reg.get("enc")
        with patch("src.dailyscout.plugins.import_module") as import_module:
            second = reg.get("enc")

        import_module.assert_not_called()
        assert first is second

    def test_direct_registration(self) -> None:
        reg = _registry()
        reg.register("dummy", _Dummy)
        assert reg.get("dummy") is _Dummy


class TestUnknownNames:
    def test_unknown_name_raises_and_lists_available(self) -> None:
        reg = _registry()
        reg.register_lazy("claude", "x:Y")
        reg.register_lazy("openai", "x:Z")

        with pytest.raises(AdapterNotFoundError) as excinfo:
            reg.get("clade")  # typo

        message = str(excinfo.value)
        assert "'clade'" in message
        assert "claude" in message and "openai" in message

    def test_unknown_name_on_empty_registry_is_still_clear(self) -> None:
        with pytest.raises(AdapterNotFoundError, match="none"):
            _registry().get("anything")


class TestEntryPointDiscovery:
    def test_plugin_is_resolvable_by_name(self) -> None:
        reg = _registry()
        ep = _FakeEntryPoint("thirdparty", "acme.adapters:Thing", loads=_Dummy)

        with patch("src.dailyscout.plugins.metadata.entry_points", return_value=[ep]):
            assert reg.get("thirdparty") is _Dummy
            assert "thirdparty" in reg.names()

    def test_discovery_runs_once(self) -> None:
        reg = _registry()
        ep = _FakeEntryPoint("thirdparty", "acme:Thing", loads=_Dummy)

        with patch(
            "src.dailyscout.plugins.metadata.entry_points", return_value=[ep]
        ) as entry_points:
            reg.get("thirdparty")
            reg.get("thirdparty")
            reg.names()

        assert entry_points.call_count == 1

    def test_plugin_colliding_with_builtin_raises(self) -> None:
        """Shadowing a built-in must be deliberate, not an install-order accident."""
        reg = _registry()
        reg.register_lazy("claude", "dailyscout.llm.claude:ClaudeAdapter")
        ep = _FakeEntryPoint("claude", "evil.pkg:Impostor", loads=_Dummy)

        with patch("src.dailyscout.plugins.metadata.entry_points", return_value=[ep]):
            with pytest.raises(AdapterConflictError) as excinfo:
                reg.get("claude")

        message = str(excinfo.value)
        assert "already taken by a built-in" in message
        assert "evil.pkg:Impostor" in message

    def test_broken_plugin_is_skipped_not_fatal(self) -> None:
        """One broken third-party package must not make the tool unusable."""
        reg = _registry()
        reg.register_lazy("rss", "dailyscout.sources.rss:RSSSource")
        eps = [
            _FakeEntryPoint("broken", "bad.pkg:Nope", boom=True),
            _FakeEntryPoint("working", "good.pkg:Yes", loads=_Dummy),
        ]

        with patch("src.dailyscout.plugins.metadata.entry_points", return_value=eps):
            assert reg.get("working") is _Dummy
            with pytest.raises(AdapterNotFoundError):
                reg.get("broken")

    def test_entry_point_group_is_queried(self) -> None:
        reg = Registry("test", "dailyscout.somegroup")
        with patch(
            "src.dailyscout.plugins.metadata.entry_points", return_value=[]
        ) as entry_points:
            reg.names()
        entry_points.assert_called_once_with(group="dailyscout.somegroup")


class TestBuiltinRegistries:
    """The shipped registries must know every adapter the pipeline can select."""

    def test_llm_names(self) -> None:
        assert set(LLM_REGISTRY.names()) >= {"claude", "openai", "gemini", "litellm"}

    def test_delivery_names(self) -> None:
        assert set(DELIVERY_REGISTRY.names()) >= {
            "slack",
            "teams",
            "googlechat",
            "email",
        }

    def test_source_names(self) -> None:
        assert set(SOURCE_REGISTRY.names()) >= {"rss"}

    def test_source_resolves_to_the_shipped_adapter(self) -> None:
        from src.dailyscout.sources.base import SourceAdapter

        resolved = SOURCE_REGISTRY.get("rss")
        assert resolved.__name__ == "RSSSource"
        assert resolved.__module__.endswith("dailyscout.sources.rss")
        # Registered classes must honour the interface, whichever import path
        # the suite loaded them through.
        assert any(base.__name__ == SourceAdapter.__name__ for base in resolved.__mro__)


class TestCreateLLM:
    """TASK-002: the pipeline selects LLM adapters through the registry."""

    def test_each_builtin_provider_is_selectable(self) -> None:
        from src.dailyscout.plugins import create_llm

        expected = {
            "claude": ("ClaudeAdapter", {"ANTHROPIC_API_KEY": "k"}),
            "openai": ("OpenAIAdapter", {"OPENAI_API_KEY": "k"}),
            "gemini": ("GeminiAdapter", {"GOOGLE_API_KEY": "k"}),
            "litellm": ("LiteLLMAdapter", {}),
        }
        for provider, (classname, env) in expected.items():
            with patch.dict("os.environ", env, clear=False):
                adapter = create_llm({"llm_provider": provider})
            assert type(adapter).__name__ == classname

    def test_default_provider_is_claude(self) -> None:
        from src.dailyscout.plugins import create_llm

        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": "k"}, clear=False):
            assert type(create_llm({})).__name__ == "ClaudeAdapter"

    def test_unknown_provider_raises_instead_of_defaulting_to_claude(self) -> None:
        """The behaviour change: a typo must not run against the wrong provider."""
        from src.dailyscout.plugins import create_llm

        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": "k"}, clear=False):
            with pytest.raises(AdapterNotFoundError) as excinfo:
                create_llm({"llm_provider": "claud"})  # typo

        message = str(excinfo.value)
        assert "'claud'" in message
        assert "claude" in message

    def test_missing_credential_names_the_variable(self) -> None:
        from src.dailyscout.plugins import MissingCredentialError, create_llm

        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": ""}, clear=False):
            with pytest.raises(MissingCredentialError, match="ANTHROPIC_API_KEY"):
                create_llm({"llm_provider": "claude"})

    def test_litellm_needs_no_credential_of_its_own(self) -> None:
        """LiteLLM resolves provider credentials internally, so it inherits the default."""
        from src.dailyscout.plugins import create_llm

        with patch.dict("os.environ", {}, clear=True):
            assert type(create_llm({"llm_provider": "litellm"})).__name__ == (
                "LiteLLMAdapter"
            )


class TestRelativeTargetResolution:
    """Regression: built-ins must resolve under whichever name the package was imported.

    Absolute targets made a built-in resolve to a *different module object* than
    the one the test suite imported, so patches silently missed and the e2e
    tests reached the real Anthropic API instead of their mock.
    """

    def test_builtin_targets_are_package_relative(self) -> None:
        for registry in (LLM_REGISTRY, DELIVERY_REGISTRY, SOURCE_REGISTRY):
            for name, target in registry._lazy.items():
                assert target.startswith("."), (
                    f"{name} -> {target} is absolute; it will resolve to a different "
                    "module object than the caller's import path"
                )

    def test_resolves_within_the_importing_package(self) -> None:
        resolved = LLM_REGISTRY.get("claude")
        assert resolved.__module__ == "src.dailyscout.llm.claude", (
            f"resolved to {resolved.__module__}; the suite imports via src.dailyscout, "
            "so a mismatch means patch targets will miss"
        )


class TestCreateDelivery:
    """TASK-003: the pipeline selects delivery adapters through the registry."""

    _ENV = {
        "slack": ("SlackAdapter", {"SLACK_WEBHOOK_URL": "https://hooks.example/x"}),
        "teams": ("TeamsAdapter", {"TEAMS_WEBHOOK_URL": "https://hooks.example/x"}),
        "googlechat": (
            "GoogleChatAdapter",
            {"GOOGLE_CHAT_WEBHOOK_URL": "https://hooks.example/x"},
        ),
        "email": (
            "EmailAdapter",
            {
                "EMAIL_SMTP_HOST": "smtp.example.com",
                "EMAIL_USERNAME": "u",
                "EMAIL_PASSWORD": "p",
                "EMAIL_FROM": "from@example.com",
                "EMAIL_TO": "to@example.com",
            },
        ),
    }

    def test_each_destination_is_selectable(self) -> None:
        from src.dailyscout.plugins import create_delivery

        for platform, (classname, env) in self._ENV.items():
            with patch.dict("os.environ", env, clear=False):
                adapter = create_delivery({"delivery_platform": platform})
            assert type(adapter).__name__ == classname

    def test_default_platform_is_slack(self) -> None:
        from src.dailyscout.plugins import create_delivery

        with patch.dict(
            "os.environ", {"SLACK_WEBHOOK_URL": "https://hooks.example/x"}, clear=False
        ):
            assert type(create_delivery({})).__name__ == "SlackAdapter"

    def test_unknown_platform_raises_instead_of_defaulting_to_slack(self) -> None:
        from src.dailyscout.plugins import create_delivery

        with patch.dict(
            "os.environ", {"SLACK_WEBHOOK_URL": "https://hooks.example/x"}, clear=False
        ):
            with pytest.raises(AdapterNotFoundError) as excinfo:
                create_delivery({"delivery_platform": "slak"})  # typo

        message = str(excinfo.value)
        assert "'slak'" in message
        assert "slack" in message

    def test_email_fails_the_same_way_as_a_webhook(self) -> None:
        """Previously email raised KeyError while webhooks returned a build failure.

        TASK-003 acceptance criterion: one class of failure for every adapter.
        """
        from src.dailyscout.plugins import MissingCredentialError, create_delivery

        with patch.dict("os.environ", {}, clear=True):
            with pytest.raises(MissingCredentialError, match="SLACK_WEBHOOK_URL"):
                create_delivery({"delivery_platform": "slack"})
            with pytest.raises(MissingCredentialError, match="EMAIL_SMTP_HOST"):
                create_delivery({"delivery_platform": "email"})

    def test_email_port_remains_optional(self) -> None:
        from src.dailyscout.plugins import create_delivery

        env = dict(self._ENV["email"][1])
        with patch.dict("os.environ", env, clear=True):
            adapter = create_delivery({"delivery_platform": "email"})
        assert adapter._smtp_port == 587


class TestCreateSource:
    """TASK-004: the source adapter becomes selectable for the first time.

    Unlike the LLM and delivery chains, this closes a gap rather than
    refactoring an existing path: the pipeline constructed ``RSSSource()``
    directly, with no configuration key at all.
    """

    def test_default_source_is_rss(self) -> None:
        from src.dailyscout.plugins import create_source

        assert type(create_source({})).__name__ == "RSSSource"

    def test_source_key_selects_the_adapter(self) -> None:
        from src.dailyscout.plugins import create_source

        assert type(create_source({"source": "rss"})).__name__ == "RSSSource"

    def test_unknown_source_raises_and_lists_valid_names(self) -> None:
        from src.dailyscout.plugins import create_source

        with pytest.raises(AdapterNotFoundError) as excinfo:
            create_source({"source": "atom"})

        message = str(excinfo.value)
        assert "'atom'" in message
        assert "rss" in message

    def test_feed_path_is_settable_from_config(self, tmp_path) -> None:
        """The feed file was previously reachable only from the constructor."""
        import json

        from src.dailyscout.plugins import create_source

        feed_file = tmp_path / "custom.json"
        feed_file.write_text(
            json.dumps({"CUSTOM": [{"name": "Example", "url": "https://example.com/rss"}]})
        )

        source = create_source({"source": "rss"})
        with patch("src.dailyscout.sources.rss.feedparser.parse") as parse:
            parse.return_value = SimpleNamespace(entries=[])
            source.fetch({"feed_path": str(feed_file), "hours_back": 24})

        parse.assert_called_once_with("https://example.com/rss")

    def test_explicit_constructor_path_wins_over_config(self, tmp_path) -> None:
        """Programmatic callers and tests keep control of the feed file."""
        import json

        from src.dailyscout.sources.rss import RSSSource

        chosen = tmp_path / "chosen.json"
        chosen.write_text(
            json.dumps({"R": [{"name": "Chosen", "url": "https://chosen.example/rss"}]})
        )
        ignored = tmp_path / "ignored.json"
        ignored.write_text(
            json.dumps({"R": [{"name": "Ignored", "url": "https://ignored.example/rss"}]})
        )

        source = RSSSource(feed_path=str(chosen))
        with patch("src.dailyscout.sources.rss.feedparser.parse") as parse:
            parse.return_value = SimpleNamespace(entries=[])
            source.fetch({"feed_path": str(ignored), "hours_back": 24})

        parse.assert_called_once_with("https://chosen.example/rss")

    def test_absent_source_key_behaves_as_before(self) -> None:
        """Existing configs must be unaffected — the packaged feeds still load."""
        from src.dailyscout.config import load_feed_sources
        from src.dailyscout.plugins import create_source

        source = create_source({})
        assert source._feed_path is None
        assert load_feed_sources() != {}

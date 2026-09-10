# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Adapter registry and plugin discovery.

Implements ADR-0010.  Adapters are resolved by name through a
:class:`Registry` rather than by hard-coded dispatch, so a third-party package
can contribute one without editing this project.

Two registration routes exist, and the distinction matters:

* **Built-ins** register *lazily*, as an import path rather than an imported
  object.  Their module is imported only when the name is actually selected.
  This is what keeps the optional extras optional — selecting Claude must not
  import the OpenAI SDK.  An eager registry (a decorator on each adapter class)
  cannot do this, because the decorator only runs once the module is imported;
  that is why the design in ADR-0002 was never implementable and was superseded.
* **Third parties** register through ``importlib.metadata`` entry points,
  discovered once on first lookup.

Selecting an unknown name raises rather than falling back to a default: a run
against the wrong provider is worse than a run that fails.
"""

from __future__ import annotations

import logging
from importlib import import_module, metadata
from typing import Any, Generic, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


class AdapterNotFoundError(LookupError):
    """Raised when no adapter is registered under the requested name."""


class AdapterConflictError(RuntimeError):
    """Raised when a plugin's name collides with an already-registered adapter.

    Shadowing a built-in should be a deliberate act, not an accident of which
    packages happen to be installed, so a collision is an error rather than a
    silent override.
    """


class Registry(Generic[T]):
    """Name-to-adapter-class registry for one adapter kind.

    Args:
        kind: Human-readable adapter kind (``"LLM"``, ``"delivery"``,
            ``"source"``), used in error messages.
        entry_point_group: The ``importlib.metadata`` entry-point group that
            third-party packages use to contribute adapters of this kind.
    """

    def __init__(self, kind: str, entry_point_group: str) -> None:
        self._kind = kind
        self._entry_point_group = entry_point_group
        self._lazy: dict[str, str] = {}
        self._loaded: dict[str, type[T]] = {}
        self._discovered = False

    def register_lazy(self, name: str, target: str) -> None:
        """Register a built-in adapter by import path, without importing it.

        Args:
            name: The value users put in their configuration.
            target: Import path in ``"package.module:ClassName"`` form.  It is
                not imported until :meth:`get` is called for this name.
        """
        self._lazy[name] = target

    def register(self, name: str, adapter: type[T]) -> None:
        """Register an already-imported adapter class.

        Used by tests and by callers holding a class directly.  Prefer
        :meth:`register_lazy` for built-ins so their modules stay unimported.
        """
        self._loaded[name] = adapter

    def names(self) -> list[str]:
        """Return every registered name, sorted, including discovered plugins."""
        self._discover()
        return sorted(set(self._lazy) | set(self._loaded))

    def get(self, name: str) -> type[T]:
        """Resolve ``name`` to an adapter class, importing it if necessary.

        Raises:
            AdapterNotFoundError: If nothing is registered under ``name``.  The
                message lists the names that are registered.
        """
        self._discover()

        if name in self._loaded:
            return self._loaded[name]

        target = self._lazy.get(name)
        if target is None:
            available = ", ".join(self.names()) or "none"
            raise AdapterNotFoundError(
                f"Unknown {self._kind} adapter {name!r}. Available: {available}."
            )

        adapter = self._import_target(target)
        self._loaded[name] = adapter
        return adapter

    def _import_target(self, target: str) -> type[T]:
        """Import ``"module:attribute"`` and return the attribute."""
        module_path, _, attribute = target.partition(":")
        module = import_module(module_path)
        return getattr(module, attribute)  # type: ignore[no-any-return]

    def _discover(self) -> None:
        """Load third-party adapters from entry points, once.

        A plugin that fails to load is logged and skipped rather than breaking
        the run: one broken third-party package should not make the tool
        unusable.  A *name collision* is different — that is a configuration
        ambiguity the user must resolve, so it propagates.
        """
        if self._discovered:
            return
        self._discovered = True

        for entry_point in metadata.entry_points(group=self._entry_point_group):
            if entry_point.name in self._lazy or entry_point.name in self._loaded:
                raise AdapterConflictError(
                    f"Plugin {entry_point.value!r} registers the {self._kind} adapter name "
                    f"{entry_point.name!r}, which is already taken by a built-in. "
                    f"Rename the plugin's entry point or uninstall it."
                )
            try:
                self._loaded[entry_point.name] = entry_point.load()
            except AdapterConflictError:
                raise
            except Exception as exc:  # pragma: no cover - defensive
                logger.warning(
                    "Could not load %s plugin %r from %s: %s",
                    self._kind,
                    entry_point.name,
                    entry_point.value,
                    exc,
                )


LLM_REGISTRY: Registry[Any] = Registry("LLM", "dailyscout.llm")
DELIVERY_REGISTRY: Registry[Any] = Registry("delivery", "dailyscout.delivery")
SOURCE_REGISTRY: Registry[Any] = Registry("source", "dailyscout.sources")

# Built-ins, registered lazily so an unselected provider's SDK is never imported.
LLM_REGISTRY.register_lazy("claude", "dailyscout.llm.claude:ClaudeAdapter")
LLM_REGISTRY.register_lazy("openai", "dailyscout.llm.openai:OpenAIAdapter")
LLM_REGISTRY.register_lazy("gemini", "dailyscout.llm.gemini:GeminiAdapter")
LLM_REGISTRY.register_lazy("litellm", "dailyscout.llm.litellm:LiteLLMAdapter")

DELIVERY_REGISTRY.register_lazy("slack", "dailyscout.delivery.slack:SlackAdapter")
DELIVERY_REGISTRY.register_lazy("teams", "dailyscout.delivery.teams:TeamsAdapter")
DELIVERY_REGISTRY.register_lazy(
    "googlechat", "dailyscout.delivery.googlechat:GoogleChatAdapter"
)
DELIVERY_REGISTRY.register_lazy("email", "dailyscout.delivery.email:EmailAdapter")

SOURCE_REGISTRY.register_lazy("rss", "dailyscout.sources.rss:RSSSource")

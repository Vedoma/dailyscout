# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Shared test fixtures and helpers."""

from datetime import datetime
from unittest.mock import patch

import pytest

from src.dailyscout.models import NewsArticle

FIXED_NOW = datetime(2026, 1, 1, 12, 0, 0)


def make_article(**kwargs) -> NewsArticle:
    """Build a deterministic NewsArticle for snapshot / contract tests."""
    defaults = {
        "title": "Test Article",
        "link": "https://example.com/test-article",
        "description": "A test article description.",
        "published": "2026-01-01",
        "source": "TestSource",
        "region": "US/NORAM",
        "relevance_score": 8,
        "category": "Tech",
        "summary": "This is a summary of the test article.",
    }
    return NewsArticle(**{**defaults, **kwargs})


@pytest.fixture()
def frozen_now():
    """Patch datetime.now to return a fixed value across delivery modules."""
    with (
        patch("src.dailyscout.delivery.slack.datetime") as mock_slack,
        patch("src.dailyscout.delivery.teams.datetime") as mock_teams,
        patch("src.dailyscout.delivery.googlechat.datetime") as mock_gchat,
        patch("src.dailyscout.delivery.email.datetime") as mock_email,
    ):
        for mock_dt in (mock_slack, mock_teams, mock_gchat, mock_email):
            mock_dt.now.return_value = FIXED_NOW
            mock_dt.side_effect = lambda *args, **kw: datetime(*args, **kw)
        yield FIXED_NOW


@pytest.fixture(autouse=True)
def isolated_store(tmp_path, monkeypatch):
    """Keep every test away from the real article store.

    Without this the suite writes to the user's own store at
    ``~/.local/share/dailyscout/articles.db``: it pollutes real data, and tests
    leak into one another — an article recorded as delivered by one test is
    then correctly suppressed as a duplicate in the next, which presents as an
    unrelated assertion failure.

    Autouse and environment-level on purpose, so a test cannot reach the real
    store by forgetting to opt in. Same class of hazard as #143.
    """
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))


@pytest.fixture(autouse=True)
def block_network(monkeypatch):
    """Refuse network access in tests, and fail any test that tried (#143).

    Every external call in this suite is meant to be mocked. When a patch
    target drifts, the mock silently stops applying and the real client runs.
    That has happened: the e2e tests made real requests to api.anthropic.com
    and received a genuine 401 - and would have made real, billed calls for
    anyone with a valid key in their shell.

    Refusing the connection is not enough on its own. The LLM adapters catch
    every exception per batch, log it, and carry on, so a refused connection
    is swallowed and the test still passes. Each attempt is therefore also
    *recorded*, and the test is failed at teardown, where no ``except`` in the
    code under test can reach.

    Only internet sockets are refused; Unix sockets and subprocesses are
    unaffected, and a test that patches ``socket.socket`` itself still works.
    """
    import socket

    attempts: list[object] = []
    real_connect = socket.socket.connect

    def guarded_connect(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            attempts.append(address)
            raise RuntimeError(
                f"Test attempted a network connection to {address!r}. "
                "Every external call must be mocked - check that the patch "
                "target matches the module the code under test imports."
            )
        return real_connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    yield
    if attempts:
        pytest.fail(
            f"Test attempted {len(attempts)} network connection(s), e.g. "
            f"{attempts[0]!r}. The code under test may have swallowed the "
            "error, but a real client ran: a mock is not applying (#143)."
        )

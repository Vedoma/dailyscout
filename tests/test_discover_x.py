# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Looking up an X account with `discover` (TASK-082, ADR-0028, @AC-x-8)."""

import json
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.discover import DiscoverError, lookup_x_account, x_handle


class Response:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


@pytest.mark.parametrize(
    ("url", "handle"),
    [
        ("https://x.com/acme", "acme"),
        ("https://x.com/@Acme_Co/", "Acme_Co"),
        ("https://twitter.com/acme", "acme"),
        ("https://mobile.twitter.com/acme", "acme"),
        ("https://x.com/acme/status/1", None),
        ("https://x.com/home", None),
        ("https://x.com/search", None),
        ("https://x.com.evil.example/acme", None),
        ("https://blog.example/acme", None),
        ("ftp://x.com/acme", None),
    ],
)
def test_profile_addresses(url, handle) -> None:
    assert x_handle(url) == handle


def test_the_lookup_asks_x_once_with_the_token(monkeypatch) -> None:
    monkeypatch.setenv("X_BEARER_TOKEN", "tok")
    answer = Response(200, {"data": {"id": "1234567890", "name": "Acme", "username": "acme"}})
    with patch("src.dailyscout.discover.requests.get", return_value=answer) as get:
        entry = lookup_x_account("acme")

    assert entry == {"username": "acme", "id": "1234567890"}
    get.assert_called_once()
    assert get.call_args.args[0] == "https://api.x.com/2/users/by/username/acme"
    assert get.call_args.kwargs["headers"]["Authorization"] == "Bearer tok"


def test_without_a_token_nothing_is_asked(monkeypatch) -> None:
    monkeypatch.delenv("X_BEARER_TOKEN", raising=False)
    with patch("src.dailyscout.discover.requests.get") as get, pytest.raises(
        DiscoverError, match="X_BEARER_TOKEN is not set"
    ):
        lookup_x_account("acme")

    get.assert_not_called()


@pytest.mark.parametrize(
    ("answer", "message"),
    [
        (Response(200, {"errors": [{"title": "Not Found Error"}]}), "X has no account @ghost"),
        (Response(401, {}), "X answered HTTP 401"),
    ],
)
def test_failures_are_one_line(monkeypatch, answer, message) -> None:
    monkeypatch.setenv("X_BEARER_TOKEN", "tok")
    with patch("src.dailyscout.discover.requests.get", return_value=answer), pytest.raises(
        DiscoverError, match=message
    ):
        lookup_x_account("ghost")


def test_the_command_prints_the_entry_and_the_paid_note(monkeypatch, tmp_path) -> None:
    """@AC-x-8."""
    monkeypatch.setenv("X_BEARER_TOKEN", "tok")
    monkeypatch.chdir(tmp_path)
    answer = Response(200, {"data": {"id": "42", "username": "acme"}})
    with patch("src.dailyscout.discover.requests.get", return_value=answer):
        result = CliRunner().invoke(cli, ["discover", "https://x.com/acme"])

    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == [{"username": "acme", "id": "42"}]
    assert "one paid user read on X" in result.stderr
    assert list(tmp_path.iterdir()) == []


def test_the_command_fails_without_a_token(monkeypatch) -> None:
    monkeypatch.delenv("X_BEARER_TOKEN", raising=False)

    result = CliRunner().invoke(cli, ["discover", "https://x.com/acme"])

    assert result.exit_code == 1 and "X_BEARER_TOKEN is not set" in result.output

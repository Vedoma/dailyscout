# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""A webhook's address is a secret and never reaches the log (C7)."""

import logging
from unittest.mock import patch

import pytest
import requests

from src.dailyscout.delivery.googlechat import GoogleChatAdapter
from src.dailyscout.delivery.slack import SlackAdapter
from src.dailyscout.delivery.teams import TeamsAdapter
from src.dailyscout.plugins import MissingCredentialError

PATH = "/services/SECRET-PART?key=SECRET-KEY"


@pytest.mark.parametrize("adapter", [SlackAdapter, TeamsAdapter, GoogleChatAdapter])
def test_a_failed_delivery_does_not_log_the_webhook(adapter, caplog) -> None:
    # What requests raises when the host cannot be reached: the URL is in it.
    error = requests.ConnectionError(
        f"HTTPSConnectionPool(host='hooks.example.org', port=443): Max retries exceeded with url: {PATH}"
    )
    with patch("requests.post", side_effect=error), caplog.at_level(logging.DEBUG):
        assert (
            adapter(webhook_url=f"https://hooks.example.org{PATH}").deliver({}) is False
        )
    assert "Error posting to" in caplog.text and "ConnectionError" in caplog.text
    assert "SECRET" not in caplog.text


@pytest.mark.parametrize("verbose", [False, True])
def test_a_run_silences_the_library_that_logs_addresses(verbose) -> None:
    from src.dailyscout.pipeline import main

    root, library = logging.getLogger(), logging.getLogger("urllib3")
    before = root.level, library.level
    try:
        # What a run sets; under pytest, basicConfig changes nothing.
        root.setLevel(logging.DEBUG if verbose else logging.INFO)
        library.setLevel(logging.NOTSET)
        with (
            patch("src.dailyscout.pipeline.load_config", return_value={}),
            patch(
                "src.dailyscout.pipeline.create_source",
                side_effect=MissingCredentialError("x"),
            ),
        ):
            main(verbose=verbose)
        # DEBUG: the path of every request. WARNING: the whole address, when the
        # headers of an answer are malformed.
        assert not logging.getLogger("urllib3.connectionpool").isEnabledFor(
            logging.DEBUG
        )
        assert not logging.getLogger("urllib3.connection").isEnabledFor(logging.WARNING)
    finally:
        root.setLevel(before[0])
        library.setLevel(before[1])

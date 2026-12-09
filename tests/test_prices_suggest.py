# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""`dailyscout prices suggest` (TASK-086, ADR-0029; @AC-prices-1 … @AC-prices-5)."""

import ast
import json
import pathlib
import re
import sys
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.config import load_config
from src.dailyscout.price_list import (
    PRICE_LIST_URL,
    PriceList,
    PriceListError,
    render,
    suggest,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]
READ_AT = datetime(2026, 12, 9, 10, 14, tzinfo=timezone.utc)
ENTRIES = {
    "claude-haiku-5-5": {
        "litellm_provider": "anthropic",
        "input_cost_per_token": 1e-07,
        "output_cost_per_token": 5e-07,
        "input_cost_per_token_above_100k_tokens": 5e-07,
    },
    "claude-sonnet-5-5": {
        "litellm_provider": "anthropic",
        "input_cost_per_token": 2e-06,
        "output_cost_per_token": 1e-05,
    },
}
LIST = PriceList(ENTRIES, PRICE_LIST_URL, READ_AT)

BASE = {"llm_provider": "claude", "model_filter": "claude-haiku-5-5"}


def _block(text: str) -> dict:
    """The pasteable ``"prices": {…}`` block, parsed as a JSON member."""
    match = re.search(r'^"prices": \{.*?^\}', text, flags=re.M | re.S)
    assert match, text
    return json.loads("{" + match.group(0) + "}")


class TestRender:
    def test_a_block_to_paste_with_its_source_and_time(self):
        """@AC-prices-1."""
        config = {**BASE, "model_summarize": "claude-sonnet-5-5"}
        text = render(suggest(config, LIST), config)

        assert PRICE_LIST_URL in text
        assert "read 2026-12-09 10:14 UTC" in text
        assert "pricing page" in text
        assert _block(text) == {
            "prices": {
                "currency": "USD",
                "models": {
                    "claude-haiku-5-5": {"input": 0.1, "output": 0.5},
                    "claude-sonnet-5-5": {"input": 2, "output": 10},
                },
            }
        }

    def test_the_pasted_block_is_a_valid_configuration(self, tmp_path):
        config = {**BASE, "model_summarize": "claude-sonnet-5-5"}
        path = tmp_path / "config.json"
        path.write_text(
            json.dumps({**config, **_block(render(suggest(config, LIST), config))})
        )

        loaded = load_config(str(path))
        assert loaded["prices"]["models"]["claude-sonnet-5-5"] == {
            "input": 2,
            "output": 10,
        }

    def test_an_unknown_model_is_named_and_left_out(self):
        """@AC-prices-2."""
        config = {**BASE, "model_summarize": "gpt-x"}
        text = render(suggest(config, LIST), config)

        assert "! gpt-x: not in the list, no suggestion." in text
        assert "gpt-x" not in _block(text)["prices"]["models"]

    def test_nothing_known_prints_no_block(self):
        config = {"llm_provider": "claude", "model": "gpt-x"}
        text = render(suggest(config, LIST), config)

        assert '"prices"' not in text
        assert "The list has no price for any configured model." in text
        assert "! gpt-x: not in the list, no suggestion." in text

    def test_a_differing_price_is_shown_beside_the_list_s(self):
        """@AC-prices-3."""
        config = {
            **BASE,
            "model_summarize": "claude-sonnet-5-5",
            "prices": {"models": {"claude-sonnet-5-5": {"input": 3, "output": 15}}},
        }
        text = render(suggest(config, LIST), config)

        assert (
            "! claude-sonnet-5-5: you set input 3, output 15; the list says 2, 10."
            in text
        )
        assert "Merge it into your prices" in text

    def test_an_equal_price_is_not_pointed_out(self):
        config = {
            **BASE,
            "prices": {"models": {"claude-haiku-5-5": {"input": 0.1, "output": 0.5}}},
        }
        assert "you set" not in render(suggest(config, LIST), config)

    def test_a_long_context_tier_is_flagged(self):
        text = render(suggest(BASE, LIST), BASE)
        assert (
            "! claude-haiku-5-5: the list prices prompts above 100K tokens higher"
            in text
        )

    def test_another_currency_is_not_converted(self):
        config = {**BASE, "prices": {"currency": "EUR", "models": {}}}
        text = render(suggest(config, LIST), config)

        assert _block(text)["prices"]["currency"] == "USD"
        assert "! Your prices are in EUR; these are USD, not converted." in text

    def test_plain_text_only(self):
        """C6: no colour or terminal codes."""
        assert "\x1b" not in render(suggest(BASE, LIST), BASE)


class TestCommand:
    def _run(self, tmp_path, config, price_list=LIST, error=None):
        path = tmp_path / "config.json"
        path.write_text(json.dumps(config))
        side = {"side_effect": error} if error else {"return_value": price_list}
        with patch("src.dailyscout.price_list.read_price_list", **side) as read:
            result = CliRunner().invoke(
                cli, ["prices", "suggest", "--config", str(path)]
            )
        return result, path, read

    def test_it_prints_the_suggestion_and_writes_nothing(self, tmp_path):
        """@AC-prices-1."""
        config = {**BASE, "prices": {"models": {}}}
        result, path, read = self._run(tmp_path, config)
        before = json.dumps(config)

        assert result.exit_code == 0, result.output
        assert _block(result.output)["prices"]["models"] == {
            "claude-haiku-5-5": {"input": 0.1, "output": 0.5}
        }
        assert path.read_text() == before
        assert sorted(p.name for p in tmp_path.iterdir()) == ["config.json"]
        read.assert_called_once_with()

    def test_an_unreadable_list_fails_and_suggests_nothing(self, tmp_path):
        """@AC-prices-4."""
        error = PriceListError("Could not read the price list at x: no route")
        result, _, _ = self._run(tmp_path, BASE, error=error)

        assert result.exit_code == 1
        assert "Could not read the price list at x: no route" in result.output
        assert '"prices"' not in result.output

    def test_an_invalid_configuration_is_refused_before_any_request(self, tmp_path):
        result, _, read = self._run(tmp_path, {**BASE, "top_n_stories": 0})

        assert result.exit_code == 1
        read.assert_not_called()

    def test_it_reads_the_configuration_from_the_environment(
        self, tmp_path, monkeypatch
    ):
        path = tmp_path / "elsewhere.json"
        path.write_text(
            json.dumps({"llm_provider": "claude", "model": "claude-sonnet-5-5"})
        )
        monkeypatch.setenv("DAILYSCOUT_CONFIG", str(path))
        with patch("src.dailyscout.price_list.read_price_list", return_value=LIST):
            result = CliRunner().invoke(cli, ["prices", "suggest"])

        assert result.exit_code == 0, result.output
        assert "claude-sonnet-5-5" in _block(result.output)["prices"]["models"]

    def test_it_is_listed(self):
        assert "prices" in CliRunner().invoke(cli, ["--help"]).output
        assert "suggest" in CliRunner().invoke(cli, ["prices", "--help"]).output


class TestRunsNeverReadTheList:
    """@AC-prices-5: only `prices suggest` reaches the list."""

    def test_only_the_command_imports_the_price_list(self):
        importers = []
        for source in (ROOT / "src/dailyscout").rglob("*.py"):
            for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
                if (
                    isinstance(node, ast.ImportFrom)
                    and node.module
                    and (node.module.endswith("price_list"))
                ):
                    importers.append(source.relative_to(ROOT).as_posix())
        assert importers == ["src/dailyscout/cli.py"]

    def test_the_list_s_address_appears_only_in_its_module(self):
        host = "BerriAI/litellm"
        holders = [
            source.relative_to(ROOT).as_posix()
            for source in (ROOT / "src/dailyscout").rglob("*.py")
            if host in source.read_text(encoding="utf-8")
        ]
        assert holders == ["src/dailyscout/price_list.py"]

    @pytest.mark.e2e
    def test_a_run_with_an_unpriced_model_requests_no_price(
        self, tmp_path, monkeypatch
    ):
        from tests.e2e.test_full_pipeline import (
            RecordingDeliveryAdapter,
            _feed_sources_dict,
            _make_filter_tool_response,
            _make_summarize_tool_response,
            _mock_feedparser_parse,
        )

        config = {
            "llm_provider": "claude",
            "delivery_platform": "slack",
            "store_path": str(tmp_path / "store.db"),
            "hours_back": 48,
            "min_relevance_score": 3,
            "batch_sleep_seconds": 0,
            "prices": {
                "currency": "USD",
                "models": {"some-other-model": {"input": 1, "output": 1}},
            },
        }
        path = tmp_path / "config.json"
        path.write_text(json.dumps(config))
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
        monkeypatch.setenv("SLACK_WEBHOOK_URL", "https://hooks.slack.com/test")
        monkeypatch.delitem(sys.modules, "src.dailyscout.price_list", raising=False)

        requested: list[str] = []

        def record(self, method, url, *args, **kwargs):
            requested.append(url)
            raise AssertionError(f"unexpected request to {url}")

        with (
            patch("requests.Session.request", record),
            patch(
                "src.dailyscout.sources.rss.load_feed_sources",
                return_value=_feed_sources_dict(),
            ),
            patch(
                "src.dailyscout.sources.rss._parse_feed",
                side_effect=_mock_feedparser_parse,
            ),
            patch("src.dailyscout.llm.claude.Anthropic") as anthropic,
            patch(
                "src.dailyscout.pipeline.create_delivery",
                return_value=RecordingDeliveryAdapter(),
            ),
            patch("logging.Logger.info") as info,
        ):
            client = MagicMock()
            client.messages.create.side_effect = [
                _make_filter_tool_response(2),
                _make_summarize_tool_response(2),
            ]
            anthropic.return_value = client
            from src.dailyscout.pipeline import main

            assert main(config_path=str(path), dry_run=False) == 0

        assert requested == []
        assert "src.dailyscout.price_list" not in sys.modules
        logged = " ".join(
            str(call.args[0]) % call.args[1:] for call in info.call_args_list
        )
        assert "no price configured" in logged

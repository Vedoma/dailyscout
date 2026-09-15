# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for src/dailyscout/pipeline.py — main() parameters."""

import logging
from unittest.mock import MagicMock, patch

from src.dailyscout.models import NewsArticle
from src.dailyscout.plugins import MissingCredentialError


def _make_article(**kwargs) -> NewsArticle:
    defaults = {
        "title": "Test Article",
        "link": "https://example.com/test",
        "description": "A test article.",
        "published": "2026-01-01",
        "source": "Test Source",
        "region": "Global",
        "relevance_score": 8,
        "category": "Tech",
    }
    return NewsArticle(**{**defaults, **kwargs})


class TestMainDryRun:
    """main(dry_run=True) must skip delivery and return 0."""

    def test_dry_run_skips_delivery(self, capsys):
        article = _make_article()

        with (
            patch("src.dailyscout.pipeline.load_config", return_value={}),
            patch("src.dailyscout.pipeline.create_source") as mock_source_fn,
            patch("src.dailyscout.pipeline.create_llm") as mock_llm_fn,
            patch("src.dailyscout.pipeline.create_delivery") as mock_delivery_fn,
        ):
            mock_source_fn.return_value.fetch.return_value = [article]
            mock_llm = MagicMock()
            mock_llm.filter_and_categorize.return_value = [article]
            mock_llm_fn.return_value = mock_llm

            from src.dailyscout.pipeline import main

            result = main(dry_run=True)

        assert result == 0
        mock_delivery_fn.assert_not_called()
        captured = capsys.readouterr()
        assert "[dry-run]" in captured.out
        assert "Test Article" in captured.out

    def test_dry_run_returns_1_when_nothing_passes_filter(self):
        article = _make_article()

        with (
            patch("src.dailyscout.pipeline.load_config", return_value={}),
            patch("src.dailyscout.pipeline.create_source") as mock_source_fn,
            patch("src.dailyscout.pipeline.create_llm") as mock_llm_fn,
            patch("src.dailyscout.pipeline.create_delivery"),
        ):
            mock_source_fn.return_value.fetch.return_value = [article]
            mock_llm = MagicMock()
            mock_llm.filter_and_categorize.return_value = []
            mock_llm_fn.return_value = mock_llm

            from src.dailyscout.pipeline import main

            result = main(dry_run=True)

        assert result == 1


class TestMainConfigPath:
    """main(config_path=...) must pass the path to load_config."""

    def test_custom_config_path_passed_to_load_config(self, tmp_path):
        custom_path = str(tmp_path / "custom.json")

        with patch("src.dailyscout.pipeline.load_config") as mock_load:
            mock_load.return_value = {}
            with (
                patch("src.dailyscout.pipeline.create_source") as mock_source_fn,
                patch(
                    "src.dailyscout.pipeline.create_llm",
                    side_effect=MissingCredentialError("ANTHROPIC_API_KEY is not set"),
                ),
            ):
                mock_source_fn.return_value.fetch.return_value = []

                from src.dailyscout.pipeline import main

                main(config_path=custom_path)

        mock_load.assert_called_once_with(custom_path)

    def test_none_config_path_passes_none_to_load_config(self):
        with patch("src.dailyscout.pipeline.load_config") as mock_load:
            mock_load.return_value = {}
            with (
                patch("src.dailyscout.pipeline.create_source") as mock_source_fn,
                patch(
                    "src.dailyscout.pipeline.create_llm",
                    side_effect=MissingCredentialError("ANTHROPIC_API_KEY is not set"),
                ),
            ):
                mock_source_fn.return_value.fetch.return_value = []

                from src.dailyscout.pipeline import main

                main(config_path=None)

        mock_load.assert_called_once_with(None)


class TestMainVerbose:
    """main(verbose=True) must configure logging at DEBUG level."""

    def test_verbose_sets_debug_level(self):
        with (
            patch("src.dailyscout.pipeline.load_config", return_value={}),
            patch("src.dailyscout.pipeline.create_source") as mock_source_fn,
            patch(
                    "src.dailyscout.pipeline.create_llm",
                    side_effect=MissingCredentialError("ANTHROPIC_API_KEY is not set"),
                ),
            patch("logging.basicConfig") as mock_basic_cfg,
        ):
            mock_source_fn.return_value.fetch.return_value = []

            from src.dailyscout.pipeline import main

            main(verbose=True)

        mock_basic_cfg.assert_called_once()
        call_kwargs = mock_basic_cfg.call_args.kwargs
        assert call_kwargs.get("level") == logging.DEBUG

    def test_non_verbose_sets_info_level(self):
        with (
            patch("src.dailyscout.pipeline.load_config", return_value={}),
            patch("src.dailyscout.pipeline.create_source") as mock_source_fn,
            patch(
                    "src.dailyscout.pipeline.create_llm",
                    side_effect=MissingCredentialError("ANTHROPIC_API_KEY is not set"),
                ),
            patch("logging.basicConfig") as mock_basic_cfg,
        ):
            mock_source_fn.return_value.fetch.return_value = []

            from src.dailyscout.pipeline import main

            main(verbose=False)

        mock_basic_cfg.assert_called_once()
        call_kwargs = mock_basic_cfg.call_args.kwargs
        assert call_kwargs.get("level") == logging.INFO

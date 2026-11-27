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


class TestMemoryAcrossRuns:
    """Pipeline-level memory behaviour (docs/spec/behavior/memory.feature)."""

    @staticmethod
    def _run(store_path, articles, deliver_ok=True):
        """Drive main() with a real store and stubbed source/LLM/delivery."""
        from src.dailyscout.store.sqlite import SQLiteArticleStore

        llm = MagicMock()
        llm.filter_and_categorize.side_effect = lambda arts, cfg: arts
        llm.generate_summaries.side_effect = lambda arts, cfg: arts
        delivery = MagicMock()
        delivery.deliver.return_value = deliver_ok
        delivery.format_message.return_value = {"blocks": []}
        source = MagicMock()
        source.fetch.return_value = list(articles)

        store = SQLiteArticleStore(path=store_path)
        with (
            patch("src.dailyscout.pipeline.load_config",
                  return_value={"store_path": store_path, "retention_days": 90}),
            patch("src.dailyscout.pipeline.create_source", return_value=source),
            patch("src.dailyscout.pipeline.create_llm", return_value=llm),
            patch("src.dailyscout.pipeline.create_delivery", return_value=delivery),
            patch("src.dailyscout.pipeline.create_store", return_value=store),
        ):
            from src.dailyscout.pipeline import main

            code = main()
        return code, delivery

    def test_article_is_not_delivered_twice(self, tmp_path):
        """@AC-memory-1 — supersedes @AC-digest-8."""
        path = str(tmp_path / "s.db")

        first_code, first_delivery = self._run(path, [_make_article()])
        second_code, second_delivery = self._run(path, [_make_article()])

        assert first_code == 0
        assert first_delivery.deliver.called
        # Nothing new: the run reports failure and delivers nothing.
        assert second_code == 1
        assert not second_delivery.deliver.called

    def test_new_articles_still_get_through(self, tmp_path):
        """@AC-memory-1, second clause."""
        path = str(tmp_path / "s.db")
        self._run(path, [_make_article()])

        fresh = _make_article()
        fresh.title = "Brand New"
        fresh.link = "https://example.com/brand-new"
        code, delivery = self._run(path, [_make_article(), fresh])

        assert code == 0
        delivered = delivery.format_message.call_args[0][0]
        assert [a.title for a in delivered] == ["Brand New"]

    def test_failed_delivery_does_not_mark_articles_as_seen(self, tmp_path):
        """@AC-memory-2 — 'seen' must mean delivered, never merely fetched.

        Otherwise a failed delivery silently loses stories nobody read, which is
        a worse failure than the duplicate this milestone removes.
        """
        path = str(tmp_path / "s.db")

        failed_code, _ = self._run(path, [_make_article()], deliver_ok=False)
        retry_code, retry_delivery = self._run(path, [_make_article()])

        assert failed_code == 1
        assert retry_code == 0
        assert retry_delivery.deliver.called

    def test_first_run_on_an_empty_store_behaves_as_before(self, tmp_path):
        """@AC-memory-3."""
        code, delivery = self._run(str(tmp_path / "s.db"), [_make_article()])
        assert code == 0
        assert delivery.deliver.called

    def test_pruning_failure_does_not_fail_the_run(self, tmp_path):
        """@AC-memory-7 — housekeeping must never cost the user their digest."""
        path = str(tmp_path / "s.db")
        with patch(
            "src.dailyscout.store.sqlite.SQLiteArticleStore.prune",
            side_effect=RuntimeError("disk is unhappy"),
        ):
            code, delivery = self._run(path, [_make_article()])

        assert code == 0
        assert delivery.deliver.called

    def test_unusable_store_fails_the_run_loudly(self, tmp_path, caplog):
        """@AC-memory-8 — never continue statelessly."""
        import logging

        from src.dailyscout.store.sqlite import SQLiteArticleStore

        blocker = tmp_path / "blocker"
        blocker.write_text("a file where a directory must be")
        store = SQLiteArticleStore(path=str(blocker / "s.db"))

        with (
            patch("src.dailyscout.pipeline.load_config", return_value={}),
            patch("src.dailyscout.pipeline.create_source"),
            patch("src.dailyscout.pipeline.create_llm"),
            patch("src.dailyscout.pipeline.create_delivery"),
            patch("src.dailyscout.pipeline.create_store", return_value=store),
            caplog.at_level(logging.ERROR),
        ):
            from src.dailyscout.pipeline import main

            code = main()

        assert code == 1
        assert str(blocker) in caplog.text

    def test_a_store_that_cannot_record_fails_the_run_after_delivery(self, tmp_path, caplog):
        """@AC-memory-8 for a write that fails after the digest was already sent.

        The store opens, then refuses writes - SQLite's query_only pragma, so the
        real StoreError path runs. The digest cannot be recalled; the run must
        say so and fail, rather than end in a traceback.
        """
        import logging

        from src.dailyscout.store.sqlite import SQLiteArticleStore

        path = str(tmp_path / "s.db")
        real_open = SQLiteArticleStore.open

        def open_read_only(self, config):
            real_open(self, config)
            self._connection.execute("PRAGMA query_only = ON")

        with (
            patch.object(SQLiteArticleStore, "open", open_read_only),
            caplog.at_level(logging.ERROR),
        ):
            articles = [_make_article(), _make_article(title="Two", link="https://example.com/2")]
            code, delivery = self._run(path, articles)

        assert delivery.deliver.called
        assert code == 1
        assert path in caplog.text  # names the store
        assert "delivered" in caplog.text and "again" in caplog.text
        assert "2 article(s)" in caplog.text


class TestProfileWarnings:
    """The user_context deprecation appears exactly once per run."""

    def test_deprecation_is_logged_once(self, caplog):
        import logging

        article = _make_article()
        llm = MagicMock()
        llm.filter_and_categorize.return_value = [article]
        with (
            patch(
                "src.dailyscout.pipeline.load_config",
                return_value={"user_context": {"industry": "fintech"}},
            ),
            patch("src.dailyscout.pipeline.create_source") as source,
            patch("src.dailyscout.pipeline.create_llm", return_value=llm),
            patch("src.dailyscout.pipeline.create_delivery"),
            caplog.at_level(logging.WARNING),
        ):
            source.return_value.fetch.return_value = [article]
            from src.dailyscout.pipeline import main

            main(dry_run=True)

        assert sum("deprecated" in r.getMessage() for r in caplog.records) == 1


class TestHandledConstructionFailures:
    """Failures before any network work end in a logged error, not a traceback (#190)."""

    def test_a_missing_optional_sdk_is_logged_and_exits_1(self, caplog):
        import logging

        sdk_missing = ImportError('Install it with: pip install "dailyscout[openai]"')
        with (
            patch("src.dailyscout.pipeline.load_config", return_value={}),
            patch("src.dailyscout.pipeline.create_source") as source,
            patch("src.dailyscout.pipeline.create_llm", side_effect=sdk_missing),
            caplog.at_level(logging.ERROR),
        ):
            from src.dailyscout.pipeline import main

            code = main()

        assert code == 1
        assert "dailyscout[openai]" in caplog.text
        assert not source.return_value.fetch.called  # nothing fetched first

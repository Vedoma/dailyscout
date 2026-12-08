# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""``dailyscout kb build`` (TASK-042, ADR-0023 The operation, Ownership).

Derived from docs/spec/behavior/knowledge-base.feature; each test names the
@AC-kb id it covers. No network: the model is a fake adapter.
"""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from src.dailyscout.cli import cli
from src.dailyscout.kb.build import MANIFEST, main
from src.dailyscout.llm.base import ArticleMentions, LLMAdapter, OrganisationMention
from src.dailyscout.models import NewsArticle
from src.dailyscout.store.base import ArticleStore
from src.dailyscout.store.sqlite import SQLiteArticleStore


class FakeLLM(LLMAdapter):
    """Says every article concerns Acme and matches 'payments'."""

    def __init__(self, fail: set[str] | None = None) -> None:
        self.batches: list[list[str]] = []
        self.fail = fail or set()

    def filter_and_categorize(self, articles, config):
        return articles

    def generate_summaries(self, articles, config):
        return articles

    def extract_mentions(self, articles, config):
        self.batches.append([a.link for a in articles])
        self._record_usage("fake-model", 100, 20)
        return [
            ArticleMentions(a, [OrganisationMention("Acme", f"About {a.title}.")], ["payments"])
            for a in articles
            if a.link not in self.fail
        ]


class NoExtraction(LLMAdapter):
    def filter_and_categorize(self, articles, config):
        return articles

    def generate_summaries(self, articles, config):
        return articles


def _article(n: int) -> NewsArticle:
    return NewsArticle(
        title=f"Story {n}",
        link=f"https://ex.com/{n}",
        description="",
        published="",
        source="Wire",
        region="",
        summary=f"Summary {n}",
    )


class Setup:
    def __init__(self, tmp_path: Path, **overrides) -> None:
        self.store_path = tmp_path / "data" / "articles.db"
        self.kb = tmp_path / "data" / "knowledge-base"
        self.config_path = tmp_path / "config.json"
        self.config = {
            "store_path": str(self.store_path),
            "kb_min_mentions": 1,
            "batch_sleep_seconds": 0,
            "profile": {"interests": ["payments"]},
            **overrides,
        }
        self.write_config()

    def write_config(self) -> None:
        self.config_path.write_text(json.dumps(self.config))

    def deliver(self, *numbers: int) -> None:
        store = SQLiteArticleStore(path=str(self.store_path))
        store.open({})
        store.record_delivery([_article(n) for n in numbers])
        store.close()

    def build(self, llm: LLMAdapter | None = None) -> int:
        llm = llm or FakeLLM()
        with patch("src.dailyscout.kb.build.create_llm", return_value=llm):
            return main(str(self.config_path))

    def files(self) -> dict[str, bytes]:
        return {
            str(p.relative_to(self.kb)): p.read_bytes()
            for p in sorted(self.kb.rglob("*"))
            if p.is_file()
        }


@pytest.fixture()
def setup(tmp_path) -> Setup:
    return Setup(tmp_path)


class TestNothingToBuildFrom:
    """@AC-kb-11."""

    def test_an_empty_store_writes_nothing_and_succeeds(self, setup, caplog) -> None:
        caplog.set_level("INFO")
        with patch("src.dailyscout.kb.build.create_llm") as create_llm:
            assert main(str(setup.config_path)) == 0
        create_llm.assert_not_called()
        assert not setup.kb.exists()
        assert "Nothing to build from yet" in caplog.text


class TestFirstBuild:
    def test_writes_the_pages_and_a_manifest(self, setup) -> None:
        setup.deliver(1, 2)
        assert setup.build() == 0

        files = setup.files()
        assert set(files) == {
            MANIFEST,
            "changelog.md",
            "index.md",
            "organisations/acme.md",
            "themes/payments.md",
            f"timeline/{datetime.now(timezone.utc):%Y-%m}.md",
        }
        manifest = json.loads(files[MANIFEST])
        assert manifest == {"format": 1, "files": sorted(set(files) - {MANIFEST})}
        assert b"About Story 1." in files["organisations/acme.md"]

    def test_the_default_location_is_beside_the_store(self, setup) -> None:
        setup.deliver(1)
        setup.build()
        assert (setup.store_path.parent / "knowledge-base" / "index.md").exists()

    def test_kb_path_moves_it(self, tmp_path) -> None:
        setup = Setup(tmp_path, kb_path=str(tmp_path / "elsewhere"))
        setup.deliver(1)
        setup.build()
        assert (tmp_path / "elsewhere" / "index.md").exists()


class TestOnlyNewArticlesCost:
    """@AC-kb-7."""

    def test_a_second_build_sends_only_what_was_delivered_since(self, setup) -> None:
        setup.deliver(1, 2)
        setup.build()
        setup.deliver(3)
        llm = FakeLLM()

        assert setup.build(llm) == 0

        assert llm.batches == [["https://ex.com/3"]]
        assert b"About Story 3." in setup.files()["organisations/acme.md"]

    def test_at_most_the_bound_is_sent_and_the_rest_is_logged(self, tmp_path, caplog) -> None:
        caplog.set_level("INFO")
        setup = Setup(tmp_path, kb_max_articles_per_build=2)
        setup.deliver(1, 2, 3, 4, 5)
        llm = FakeLLM()

        setup.build(llm)

        assert sum(len(b) for b in llm.batches) == 2
        assert "3 left for later builds" in caplog.text
        llm = FakeLLM()
        setup.build(llm)
        assert sum(len(b) for b in llm.batches) == 2

    def test_usage_and_time_are_logged(self, setup, caplog) -> None:
        caplog.set_level("INFO")
        setup.deliver(1)
        setup.build()
        assert "LLM usage: fake-model — 1 call(s), 100 input / 20 output tokens" in caplog.text
        assert "Knowledge base build finished in" in caplog.text

    def test_articles_that_failed_are_sent_again_next_time(self, setup, caplog) -> None:
        setup.deliver(1, 2)
        assert setup.build(FakeLLM(fail={"https://ex.com/2"})) == 0
        assert "1 article(s) could not be extracted" in caplog.text

        llm = FakeLLM()
        setup.build(llm)
        assert llm.batches == [["https://ex.com/2"]]

    def test_a_build_where_nothing_could_be_extracted_fails(self, setup) -> None:
        setup.deliver(1)
        assert setup.build(FakeLLM(fail={"https://ex.com/1"})) == 1
        assert not setup.kb.exists()


class TestReproducible:
    """@AC-kb-3."""

    def test_deleted_and_rebuilt_gives_the_same_bytes_and_calls_no_model(
        self, setup
    ) -> None:
        setup.deliver(1, 2)
        setup.build()
        before = setup.files()
        for path in sorted(setup.kb.rglob("*"), reverse=True):
            path.unlink() if path.is_file() else path.rmdir()

        with patch("src.dailyscout.kb.build.create_llm") as create_llm:
            assert main(str(setup.config_path)) == 0

        create_llm.assert_not_called()
        assert setup.files() == before

    def test_a_rebuild_with_nothing_new_rewrites_nothing(self, setup, caplog) -> None:
        caplog.set_level("INFO")
        setup.deliver(1)
        setup.build()
        setup.build()
        assert "0 written, 0 removed" in caplog.text


class TestCitationsOutlivePruning:
    """@AC-kb-4."""

    def test_a_pruned_article_is_still_cited(self, setup) -> None:
        setup.deliver(1)
        setup.build()
        store = SQLiteArticleStore(path=str(setup.store_path))
        store.open({})
        assert store.prune(datetime.now(timezone.utc) + timedelta(days=1)) == 1
        store.close()
        for path in setup.kb.rglob("*.md"):
            path.unlink()

        assert setup.build() == 0

        page = setup.files()["organisations/acme.md"]
        assert b"About Story 1." in page and b"(https://ex.com/1)" in page


class TestOwnership:
    """@AC-kb-5."""

    def test_notes_are_never_touched(self, setup) -> None:
        setup.deliver(1)
        notes = setup.kb / "notes"
        notes.mkdir(parents=True)
        (notes / "acme.md").write_text("my thoughts")
        setup.build()
        setup.config["profile"] = {}
        setup.write_config()
        setup.build()

        assert (notes / "acme.md").read_text() == "my thoughts"
        assert "notes/acme.md" not in json.loads(setup.files()[MANIFEST])["files"]

    def test_a_foreign_file_stops_the_build_before_anything_is_written(
        self, setup, caplog
    ) -> None:
        setup.deliver(1)
        (setup.kb / "organisations").mkdir(parents=True)
        (setup.kb / "organisations" / "acme.md").write_text("mine")

        assert setup.build() == 1

        assert setup.files() == {"organisations/acme.md": b"mine"}
        assert "organisations/acme.md exists and was not written by" in caplog.text

    def test_a_reader_file_the_build_would_not_write_is_left_alone(self, setup) -> None:
        setup.deliver(1)
        setup.kb.mkdir(parents=True)
        (setup.kb / "ideas.md").write_text("mine")
        assert setup.build() == 0
        assert (setup.kb / "ideas.md").read_text() == "mine"

    def test_owned_files_no_longer_produced_are_deleted(self, setup) -> None:
        setup.deliver(1)
        setup.build()
        assert "themes/payments.md" in setup.files()

        setup.config["profile"] = {}
        setup.write_config()
        assert setup.build() == 0

        files = setup.files()
        assert "themes/payments.md" not in files
        assert "themes/payments.md" not in json.loads(files[MANIFEST])["files"]

    def test_an_unreadable_manifest_stops_the_build(self, setup, caplog) -> None:
        setup.deliver(1)
        setup.kb.mkdir(parents=True)
        (setup.kb / MANIFEST).write_text("not json")
        assert setup.build() == 1
        assert "not a manifest this build can read" in caplog.text
        assert not (setup.kb / "index.md").exists()

    def test_an_edited_page_the_build_owns_is_overwritten(self, setup) -> None:
        setup.deliver(1)
        setup.build()
        page = setup.kb / "organisations" / "acme.md"
        original = page.read_bytes()
        page.write_text("edited")
        setup.build()
        assert page.read_bytes() == original


class TestUnsupported:
    def test_a_provider_without_extraction_is_one_line_and_exit_1(
        self, setup, caplog
    ) -> None:
        setup.deliver(1)
        assert setup.build(NoExtraction()) == 1
        assert "NoExtraction does not support the knowledge base." in caplog.text
        assert "Traceback" not in caplog.text

    def test_a_store_without_kb_support_is_one_line_and_exit_1(
        self, setup, caplog
    ) -> None:
        class OldStore(ArticleStore):
            def open(self, config):
                pass

            def has_delivered(self, link):
                return False

            def record_delivery(self, articles):
                pass

            def delivered_between(self, start, end):
                return []

            def prune(self, older_than):
                return 0

            def close(self):
                pass

        with patch("src.dailyscout.kb.build.create_store", return_value=OldStore()):
            assert main(str(setup.config_path)) == 1
        assert "OldStore does not support the knowledge base." in caplog.text


class TestCommandLine:
    def test_kb_build_runs_the_build_with_the_config(self, setup) -> None:
        with patch("src.dailyscout.kb.build.main", return_value=0) as build:
            result = CliRunner().invoke(cli, ["kb", "build", "--config", "c.json"])
        assert result.exit_code == 0
        build.assert_called_once_with(config_path="c.json", verbose=False)

    def test_kb_build_exits_with_the_builds_code(self, setup) -> None:
        with patch("src.dailyscout.kb.build.main", return_value=1):
            result = CliRunner().invoke(cli, ["kb", "build"])
        assert result.exit_code == 1

    def test_a_bad_config_is_reported_without_a_traceback(self, tmp_path) -> None:
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"kb_min_mentions": 0}))
        result = CliRunner().invoke(cli, ["kb", "build", "--config", str(path)])
        assert result.exit_code == 1
        assert "Traceback" not in result.output

    def test_run_never_builds_the_knowledge_base(self) -> None:
        source = Path("src/dailyscout/pipeline.py").read_text()
        assert "from .kb" not in source and "extract_mentions" not in source

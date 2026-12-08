# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for scripts/spec-lint.mjs, the C3 checks ported from sdd-starter.

Each test builds a scratch repository tree and asserts on the findings the
linter prints. Other checks report on documents the scratch tree omits, so
tests look for their own finding rather than the exit code.
"""

import pathlib
import shutil
import subprocess

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts/spec-lint.mjs"

pytestmark = pytest.mark.skipif(
    shutil.which("node") is None, reason="node not installed"
)


def _spec(header: str, history: list[str]) -> str:
    rows = "\n".join(f"| {v} | 2026-01-01 | change |" for v in history)
    return (
        f"# Spec\n\n**Version:** {header} | **Status:** Draft\n\n"
        f"## 10. Revision History\n\n| Version | Date | Change |\n|---|---|---|\n{rows}\n"
    )


def _log(current: str, cites: list[str] = ()) -> str:
    rows = "\n".join(
        f"| 1.{i} | AMEND-{i} | {c} delivered |" for i, c in enumerate(cites, 1)
    )
    return (
        "# Spec Version Log\n\n## Current Version\n\n| Field | Value |\n|---|---|\n"
        f"| **Spec Version** | {current} |\n\n## Changelog\n\n"
        f"| Version | Amendment ID | Summary |\n|---|---|---|\n{rows}\n"
    )


def _registry(rows: list[tuple[str, str]]) -> str:
    body = "\n".join(f"| {i} | title | {s} |" for i, s in rows)
    return f"# Changes\n\n| ID | Title | Status |\n|---|---|---|\n{body}\n"


def _change(root: pathlib.Path, path: str, status: str, tasks: str = "") -> None:
    d = root / "docs/changes" / path
    d.mkdir(parents=True)
    (d / "proposal.md").write_text(f"# {path}\n\n**Status:** {status}\n")
    if tasks:
        (d / "tasks.md").write_text(tasks)


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "docs/spec").mkdir(parents=True)
    (tmp_path / "docs/changes/archive").mkdir(parents=True)
    (tmp_path / "docs/spec/technical-spec.md").write_text(
        _spec("1.2", ["1.0", "1.2", "1.1"])
    )
    (tmp_path / "SPEC_VERSION.md").write_text(_log("1.2", ["CHANGE-0001"]))
    (tmp_path / "docs/changes/README.md").write_text(
        _registry([("CHANGE-0001", "Delivered")])
    )
    _change(tmp_path, "archive/CHANGE-0001-store", "Delivered")
    return tmp_path


def _lint(root: pathlib.Path) -> str:
    return subprocess.run(
        ["node", str(SCRIPT)], cwd=root, capture_output=True, text=True, check=False
    ).stdout


def _c3_c8(out: str) -> list[str]:
    return [line for line in out.splitlines() if "[C3]" in line or "[C8]" in line]


def test_a_consistent_tree_has_no_c3_or_c8_findings(repo):
    assert _c3_c8(_lint(repo)) == []


class TestVersionRecords:
    def test_spec_version_behind_the_revision_history_is_an_error(self, repo):
        (repo / "SPEC_VERSION.md").write_text(_log("1.1", ["CHANGE-0001"]))
        out = _lint(repo)
        assert (
            "error   [C3] docs/spec/technical-spec.md Revision History is at 1.2" in out
        )

    def test_versions_compare_numerically_not_as_text(self, repo):
        (repo / "docs/spec/technical-spec.md").write_text(
            _spec("1.10", ["1.9", "1.10"])
        )
        (repo / "SPEC_VERSION.md").write_text(_log("1.10", ["CHANGE-0001"]))
        assert _c3_c8(_lint(repo)) == []

    def test_a_stale_spec_header_is_an_error(self, repo):
        (repo / "docs/spec/technical-spec.md").write_text(_spec("1.1", ["1.0", "1.2"]))
        assert "header says Version 1.1" in _lint(repo)

    @pytest.mark.parametrize("doc", ["milestones.md", "backlog.md"])
    def test_a_plan_citing_an_older_spec_is_an_error(self, repo, doc):
        (repo / "docs/plan").mkdir()
        (repo / "docs/plan" / doc).write_text("# Plan\n\n**Spec Version:** 1.1 |\n")
        assert (
            f"docs/plan/{doc} header says Spec Version 1.1, but SPEC_VERSION.md "
            "Current Version is 1.2" in _lint(repo)
        )

    def test_a_plan_citing_the_current_spec_passes(self, repo):
        (repo / "docs/plan").mkdir()
        (repo / "docs/plan/backlog.md").write_text(
            "# Plan\n\n**Spec Version:** 1.2 |\n"
        )
        assert _c3_c8(_lint(repo)) == []


class TestChangeRegistry:
    def test_a_change_without_a_registry_row_is_an_error(self, repo):
        _change(repo, "CHANGE-0002-reports", "Proposed")
        assert "missing a registry row for CHANGE-0002" in _lint(repo)

    def test_a_status_mismatch_is_an_error(self, repo):
        (repo / "docs/changes/README.md").write_text(
            _registry([("CHANGE-0001", "Accepted")])
        )
        assert 'lists CHANGE-0001 as "Accepted"' in _lint(repo)

    def test_a_row_without_its_directory_is_a_deleted_change(self, repo):
        (repo / "docs/changes/README.md").write_text(
            _registry([("CHANGE-0001", "Delivered"), ("CHANGE-0002", "Proposed")])
        )
        assert "error   [C8] docs/changes/README.md lists CHANGE-0002" in _lint(repo)

    def test_an_issue_numbered_change_is_an_error(self, repo):
        _change(repo, "CHANGE-42-thing", "Proposed")
        assert "is not named CHANGE-NNNN-slug" in _lint(repo)

    def test_the_bare_upstream_form_is_accepted(self, repo):
        _change(repo, "CHANGE-0002", "Proposed")
        (repo / "docs/changes/README.md").write_text(
            _registry([("CHANGE-0001", "Delivered"), ("CHANGE-0002", "Proposed")])
        )
        assert _c3_c8(_lint(repo)) == []


class TestChangeLifecycle:
    def test_a_delivered_change_outside_archive_is_an_error(self, repo):
        _change(repo, "CHANGE-0002-reports", "Delivered")
        (repo / "docs/changes/README.md").write_text(
            _registry([("CHANGE-0001", "Delivered"), ("CHANGE-0002", "Delivered")])
        )
        assert "CHANGE-0002-reports is Delivered but still sits outside" in _lint(repo)

    def test_an_archived_change_must_be_cited_in_the_changelog(self, repo):
        (repo / "SPEC_VERSION.md").write_text(_log("1.2"))
        assert "no Changelog row referencing CHANGE-0001" in _lint(repo)

    def test_an_archived_change_must_be_delivered(self, repo):
        (repo / "docs/changes/archive/CHANGE-0001-store/proposal.md").write_text(
            "**Status:** Accepted\n"
        )
        (repo / "docs/changes/README.md").write_text(
            _registry([("CHANGE-0001", "Accepted")])
        )
        assert "only a Delivered change is archived" in _lint(repo)

    def test_all_tasks_ticked_on_an_active_change_only_warns(self, repo):
        _change(repo, "CHANGE-0002-reports", "Accepted", "- [x] one\n- [x] two\n")
        (repo / "docs/changes/README.md").write_text(
            _registry([("CHANGE-0001", "Delivered"), ("CHANGE-0002", "Accepted")])
        )
        out = _lint(repo)
        assert "warning [C3] docs/changes/CHANGE-0002-reports: every task box" in out
        assert _c3_c8(out) == [
            line for line in _c3_c8(out) if line.startswith("warning")
        ]

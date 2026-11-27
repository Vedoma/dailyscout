# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Tests for .github/scripts/adr-status.mjs, the /adr PR-comment automation.

Run against a scratch ADR directory using this repository's NNNN-title.md
naming. The script was written for the upstream ADR-NNNN-title.md form; these
pin the three places that assumption broke.
"""

import pathlib
import shutil
import subprocess

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / ".github/scripts/adr-status.mjs"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _adr(number: str, slug: str, status: str) -> str:
    return (
        f"---\nstatus: '{status}'\ndate: 2026-01-01\ndecision-makers: [someone]\n---\n\n"
        f"# ADR-{number}: {slug}\n\n## Status history\n\n- 2026-01-01 - {status} by @someone\n\n"
        "## Context\n\nText.\n"
    )


def _registry(rows: list[tuple[str, str, str]]) -> str:
    body = "\n".join(f"| [{n}]({f}) | Title {n} | {s} |" for n, f, s in rows)
    return f"# ADRs\n\n| ADR | Title | Status |\n|-----|-------|--------|\n{body}\n\n## After\n"


@pytest.fixture()
def adr_dir(tmp_path):
    d = tmp_path / "adr"
    d.mkdir()
    (d / "0011-old-store.md").write_text(_adr("0011", "Old store", "accepted"))
    (d / "0014-new-thing.md").write_text(_adr("0014", "New thing", "proposed"))
    rows = [("0011", "0011-old-store.md", "accepted"), ("0014", "0014-new-thing.md", "proposed")]
    (d / "README.md").write_text(_registry(rows))
    return d


def _run(adr_dir, comment: str, file: str = "0014-new-thing.md") -> dict[str, str]:
    out = adr_dir.parent / "out.txt"
    env = {
        "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
        "ADR_DIR": str(adr_dir),
        "ADR_FILE": str(adr_dir / file),
        "COMMENT_BODY": comment,
        "ACTOR": "akei9",
        "PR_NUMBER": "200",
        "DATE": "2026-11-27",
        "GITHUB_OUTPUT": str(out),
    }
    result = subprocess.run(["node", str(SCRIPT)], env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return dict(line.split("=", 1) for line in out.read_text().splitlines() if "=" in line)


def test_summary_names_the_adr_by_number(adr_dir):
    """Was 'ADR-new accepted': the id came from the second dash-segment."""
    outputs = _run(adr_dir, "/adr accept")
    assert outputs["ok"] == "true"
    assert outputs["summary"] == "ADR-0014 accepted"


def test_accept_updates_the_adr_front_matter(adr_dir):
    _run(adr_dir, "/adr accept")
    text = (adr_dir / "0014-new-thing.md").read_text()
    assert "status: 'accepted'" in text
    assert "accepted by @akei9 (#200)" in text


def test_accept_updates_the_registry_row(adr_dir):
    """Previously the registry kept saying 'proposed' after acceptance."""
    outputs = _run(adr_dir, "/adr accept")
    readme = adr_dir / "README.md"
    row = next(l for l in readme.read_text().splitlines() if "0014-new-thing.md" in l)
    assert row.endswith("| accepted |"), row
    assert str(readme) in outputs["changed"]


def test_no_second_registry_is_written(adr_dir):
    """README.md is the only registry; the site renders it as the ADR index."""
    (adr_dir / "index.md").write_text(_registry([("0014", "0014-new-thing.md", "proposed")]))
    outputs = _run(adr_dir, "/adr accept")
    assert "| proposed |" in (adr_dir / "index.md").read_text()
    assert "index.md" not in outputs["changed"]


def test_registry_rows_for_other_adrs_are_untouched(adr_dir):
    _run(adr_dir, "/adr accept")
    readme = (adr_dir / "README.md").read_text()
    assert "| [0011](0011-old-store.md) | Title 0011 | accepted |" in readme
    assert readme.endswith("## After\n"), "content after the table was disturbed"


def test_supersede_finds_a_target_named_nnnn_title(adr_dir):
    """Was 'Cannot find ADR-0011 to supersede': lookup required ADR-0011-*.md."""
    outputs = _run(adr_dir, "/adr accept supersedes ADR-0011")
    assert outputs["ok"] == "true", outputs.get("error")
    assert outputs["summary"] == "ADR-0014 accepted, ADR-0011 superseded"
    old = (adr_dir / "0011-old-store.md").read_text()
    assert "status: 'superseded by ADR-0014'" in old


def test_supersede_updates_the_target_registry_row(adr_dir):
    _run(adr_dir, "/adr accept supersedes ADR-0011")
    row = next(
        l for l in (adr_dir / "README.md").read_text().splitlines() if "0011-old-store.md" in l
    )
    assert row.endswith("| superseded by ADR-0014 |")


def test_changed_files_are_listed_once(adr_dir):
    outputs = _run(adr_dir, "/adr accept supersedes ADR-0011")
    files = outputs["changed"].split()
    assert len(files) == len(set(files))


def test_upstream_filename_form_still_works(tmp_path):
    d = tmp_path / "adr"
    d.mkdir()
    (d / "ADR-0002-thing.md").write_text(_adr("0002", "Thing", "proposed"))
    (d / "README.md").write_text(_registry([("0002", "ADR-0002-thing.md", "proposed")]))
    outputs = _run(d, "/adr accept", file="ADR-0002-thing.md")
    assert outputs["summary"] == "ADR-0002 accepted"

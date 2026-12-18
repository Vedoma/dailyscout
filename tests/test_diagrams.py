# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The documentation's diagrams: drawn from docs/diagrams/, committed up to date.

Every diagram exists in a light and a dark variant, is well-formed SVG, and carries
a title and a description for screen readers (C6).
"""

import importlib.util
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SVG = "{http://www.w3.org/2000/svg}"


def _load_build():
    path = ROOT / "docs" / "diagrams" / "build.py"
    spec = importlib.util.spec_from_file_location("diagrams_build", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["diagrams_build"] = module
    spec.loader.exec_module(module)
    return module


build = _load_build()
FILES, WARNINGS = build.render_all()


def test_the_committed_svgs_match_the_code() -> None:
    """Run ``python3 docs/diagrams/build.py`` when this fails."""
    assert build.main(["--check"]) == 0


def test_every_diagram_has_a_light_and_a_dark_variant() -> None:
    for name in build.DIAGRAMS:
        assert {f"{name}.svg", f"{name}-dark.svg"} <= FILES.keys()


def test_no_label_is_expected_to_overflow() -> None:
    assert WARNINGS == []


@pytest.mark.parametrize("name", sorted(FILES))
def test_each_svg_is_well_formed_and_described(name: str) -> None:
    root = ET.fromstring(FILES[name])
    assert root.get("role") == "img"
    title = root.find(f"{SVG}title")
    desc = root.find(f"{SVG}desc")
    assert title is not None and title.text
    assert desc is not None and len(desc.text or "") > 80


def test_the_build_writes_only_what_changed(tmp_path) -> None:
    assert build.main(["--out", str(tmp_path)]) == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(FILES)
    assert build.main(["--out", str(tmp_path), "--check"]) == 0
    (tmp_path / "overview.svg").write_text("stale", encoding="utf-8")
    assert build.main(["--out", str(tmp_path), "--check"]) == 1

#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Draw the documentation's diagrams, a light and a dark SVG of each.

    python3 docs/diagrams/build.py           # write them to docs/mkdocs/assets/diagrams/
    python3 docs/diagrams/build.py --check   # fail if a committed SVG is out of date

Standard library only. See docs/diagrams/README.md for why and how.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import adapters  # noqa: E402
import knowledge_base  # noqa: E402
import overview  # noqa: E402
import research_answer  # noqa: E402
import safety  # noqa: E402
import schedule  # noqa: E402
import stakes  # noqa: E402
from kit import THEMES, Canvas  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "mkdocs" / "assets" / "diagrams"

DIAGRAMS = {
    "overview": overview,
    "schedule": schedule,
    "knowledge-base": knowledge_base,
    "research-answer": research_answer,
    "adapters": adapters,
    "safety": safety,
    "stakes": stakes,
}


def render_all() -> tuple[dict[str, str], list[str]]:
    """Every diagram in every theme, keyed by file name, and any layout warnings."""
    files: dict[str, str] = {}
    warnings: list[str] = []
    for name, module in DIAGRAMS.items():
        for theme in THEMES:
            canvas = Canvas(theme, *module.SIZE, module.TITLE, module.DESC)
            module.draw(canvas)
            suffix = "" if theme.name == "light" else "-dark"
            files[f"{name}{suffix}.svg"] = canvas.render()
            if theme.name == "light":
                warnings += canvas.warnings
    return files, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare, do not write")
    parser.add_argument("--out", type=Path, default=OUT, help="where the SVGs go")
    args = parser.parse_args(argv)

    files, warnings = render_all()
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)
    stale = [n for n, svg in files.items() if _read(args.out / n) != svg]
    if args.check:
        for name in stale:
            print(
                f"out of date: {name} (run python3 docs/diagrams/build.py)",
                file=sys.stderr,
            )
        return 1 if stale else 0
    args.out.mkdir(parents=True, exist_ok=True)
    for name in stale:
        (args.out / name).write_text(files[name], encoding="utf-8")
    print(f"{len(files)} diagrams, {len(stale)} written to {args.out}")
    return 0


def _read(path: Path) -> str | None:
    return path.read_text(encoding="utf-8") if path.exists() else None


if __name__ == "__main__":
    sys.exit(main())

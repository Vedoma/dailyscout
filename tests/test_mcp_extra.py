# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The optional ``mcp`` extra (TASK-050, ADR-0024 The MCP server)."""

import ast
import pathlib
import tomllib

ROOT = pathlib.Path(__file__).resolve().parents[1]
PYPROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text())
#: The only module allowed to import the SDK (TASK-051 adds it).
SERVER = "kb/serve.py"


def test_the_extra_installs_the_official_sdk_below_the_next_major() -> None:
    assert PYPROJECT["project"]["optional-dependencies"]["mcp"] == ["mcp>=2.3,<3"]


def test_the_core_dependencies_do_not_include_it() -> None:
    assert not any(
        dep.split(">")[0].split("=")[0].strip() == "mcp"
        for dep in PYPROJECT["project"]["dependencies"]
    )


def _imports_mcp(path: pathlib.Path) -> bool:
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            if any(a.name == "mcp" or a.name.startswith("mcp.") for a in node.names):
                return True
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            if node.module == "mcp" or node.module.startswith("mcp."):
                return True
    return False


def test_nothing_but_the_server_imports_it() -> None:
    package = ROOT / "src" / "dailyscout"
    offenders = [
        str(path.relative_to(package))
        for path in sorted(package.rglob("*.py"))
        if str(path.relative_to(package)) != SERVER and _imports_mcp(path)
    ]
    assert offenders == []

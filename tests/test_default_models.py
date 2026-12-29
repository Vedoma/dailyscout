# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Every provider's default model, and that the example and the docs agree (#616)."""

import json
import re
from importlib import import_module
from pathlib import Path

import pytest

from src.dailyscout.config import _DEFAULT_CONFIG, load_config
from src.dailyscout.default_models import DEFAULT_MODELS

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs" / "mkdocs"

#: Names their providers have retired, or will by 14 January 2027.
RETIRED = re.compile(
    r"claude-(3|sonnet-4-(2|0|5)|opus-4-(2|0|1))|gemini-(1|2\.0)|gpt-(3|4)"
)


def _load(tmp_path, **config):
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    return load_config(str(path))


@pytest.mark.parametrize("provider", ["claude", "openai", "gemini", "litellm"])
class TestEachProvider:
    def test_gets_its_own_default_model(self, provider, tmp_path):
        """Naming only the provider used to send it Claude's model."""
        config = _load(tmp_path, llm_provider=provider)
        assert config["model"] == DEFAULT_MODELS[provider]

    def test_keeps_the_model_the_reader_set(self, provider, tmp_path):
        config = _load(tmp_path, llm_provider=provider, model="mine")
        assert config["model"] == "mine"

    def test_adapter_falls_back_to_the_same_model(self, provider):
        adapter = import_module(f"src.dailyscout.llm.{provider}")
        assert adapter._DEFAULT_MODEL == DEFAULT_MODELS[provider]

    def test_is_documented(self, provider):
        row = f"| `{provider}` | `{DEFAULT_MODELS[provider]}` |"
        assert row in (DOCS / "reference" / "configuration.md").read_text()


def test_without_a_file_or_a_provider_the_default_is_claudes(tmp_path):
    assert _DEFAULT_CONFIG["model"] == DEFAULT_MODELS["claude"]
    assert _load(tmp_path)["model"] == DEFAULT_MODELS["claude"]


def test_the_example_configuration_names_the_defaults():
    example = json.loads((ROOT / "config.example.json").read_text())
    assert example["model"] == DEFAULT_MODELS[example["llm_provider"]]
    for provider in ("claude", "openai", "gemini"):
        assert example["_model_examples"][provider] == DEFAULT_MODELS[provider]


def test_nothing_a_reader_copies_names_a_retired_model():
    pages = [ROOT / "README.md", ROOT / "config.example.json", *DOCS.rglob("*.md")]
    # The published ADRs are records of their day, linked in at build time.
    named = {
        f"{page.relative_to(ROOT)}: {match[0]}"
        for page in pages
        if "adr" not in page.relative_to(ROOT).parts
        for match in RETIRED.finditer(page.read_text())
    }
    assert named == set()

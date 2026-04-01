# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Click CLI entry-point for Daily Scout.

Provides the ``dailyscout`` console script with ``run`` and ``init``
subcommands.  Registered via ``[project.scripts]`` in ``pyproject.toml``.
"""

import json
import os

import click

from .config import _DEFAULT_CONFIG
from .pipeline import main as pipeline_main


@click.group()
def cli() -> None:
    """Daily Scout — AI-powered news curation."""


@cli.command()
@click.option("--config", default=None, help="Path to config file.")
@click.option("--dry-run", is_flag=True, help="Fetch + filter only, skip delivery.")
@click.option("--verbose", is_flag=True, help="Set log level to DEBUG.")
def run(config: str | None, dry_run: bool, verbose: bool) -> None:
    """Execute the full pipeline: fetch → filter → summarise → deliver.

    Config resolution order: ``--config`` flag → ``DAILYSCOUT_CONFIG``
    environment variable → default path.

    Raises:
        SystemExit: With the pipeline's integer return code (0 or 1).
    """
    config_path = config or os.environ.get("DAILYSCOUT_CONFIG") or None
    raise SystemExit(
        pipeline_main(config_path=config_path, dry_run=dry_run, verbose=verbose)
    )


@cli.command()
def init() -> None:
    """Scaffold a starter ``config.json`` in the current directory.

    Writes the built-in ``_DEFAULT_CONFIG`` as formatted JSON.  No-ops if
    ``config.json`` already exists (idempotent).
    """
    dest = os.path.join(os.getcwd(), "config.json")
    if os.path.exists(dest):
        click.echo(f"config.json already exists at {dest} — skipping.")
        return

    with open(dest, "w") as f:
        json.dump(_DEFAULT_CONFIG, f, indent=2)
        f.write("\n")
    click.echo(f"Created config.json at {dest}")
    click.echo("Edit it to set your llm_provider, delivery_platform, and API keys.")

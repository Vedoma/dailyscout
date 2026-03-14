"""Click CLI entry-point for Daily Scout."""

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
    """Execute the full pipeline: fetch → filter → summarise → deliver."""
    config_path = config or os.environ.get("DAILYSCOUT_CONFIG") or None
    raise SystemExit(
        pipeline_main(config_path=config_path, dry_run=dry_run, verbose=verbose)
    )


@cli.command()
def init() -> None:
    """Scaffold a starter config file in the current directory."""
    dest = os.path.join(os.getcwd(), "config.json")
    if os.path.exists(dest):
        click.echo(f"config.json already exists at {dest} — skipping.")
        return

    with open(dest, "w") as f:
        json.dump(_DEFAULT_CONFIG, f, indent=2)
        f.write("\n")
    click.echo(f"Created config.json at {dest}")
    click.echo("Edit it to set your llm_provider, delivery_platform, and API keys.")

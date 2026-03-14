"""Click CLI entry-point for Daily Scout."""

import os
import shutil

import click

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

    example = os.path.join(os.path.dirname(__file__), "..", "..", "config.example.json")
    example = os.path.normpath(example)
    if not os.path.exists(example):
        click.echo("Error: config.example.json not found.", err=True)
        raise SystemExit(1)

    shutil.copy(example, dest)
    click.echo(f"Created config.json at {dest}")
    click.echo("Edit it to set your llm_provider, delivery_platform, and API keys.")

# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Click CLI entry-point for Daily Scout.

Provides the ``dailyscout`` console script with ``run``, ``init``, ``check``,
``report``, ``kb build``, ``kb ask`` and ``kb serve`` subcommands.  Registered via ``[project.scripts]`` in ``pyproject.toml``.
"""

import json
import os
from typing import Any

import click

from .config import _DEFAULT_CONFIG
from .kb.areas import AREAS
from .pipeline import main as pipeline_main


@click.group()
def cli() -> None:
    """Daily Scout — reads ahead, reports back."""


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


@cli.command()
@click.option("--config", default=None, help="Path to config file.")
def check(config: str | None) -> None:
    """Validate a config file without running the pipeline.

    Reports every problem found, not just the first, and lists the environment
    variables the resolved configuration will require.  Makes no network call
    and reads no credential value — only the names are reported, so this is
    safe to run and to paste into an issue.
    """
    from .config import ConfigError, load_config
    from .config_schema import required_credentials
    from .plugins import (
        DELIVERY_REGISTRY,
        LLM_REGISTRY,
        SOURCE_REGISTRY,
        STORE_REGISTRY,
        AdapterNotFoundError,
    )

    path = config or os.environ.get("DAILYSCOUT_CONFIG") or None

    problems: list[str] = []
    resolved: dict[str, Any] | None
    try:
        resolved = load_config(path)
    except ConfigError as exc:
        # Keep going with the configuration that failed, so its adapter names
        # are checked too: one run of `check` reports every problem.
        problems.extend(exc.problems)
        resolved = exc.config
    except json.JSONDecodeError as exc:
        click.echo(f"✗ {path or 'config.json'} is not valid JSON: {exc}")
        raise SystemExit(1) from None

    # Adapter names are validated against the registry rather than a hard-coded
    # list, so a third-party adapter is accepted and a typo is still caught.
    if resolved is not None:
        # source may be a list (ADR-0015): every listed name must resolve, and
        # each unknown one is named by its index.
        if not any(problem.startswith("source") for problem in problems):
            names = resolved.get("source", "rss")
            listed = isinstance(names, list)
            for index, name in enumerate(names if listed else [names]):
                try:
                    SOURCE_REGISTRY.get(name)
                except AdapterNotFoundError as exc:
                    label = f"source[{index}]" if listed else "source"
                    problems.append(f"{label}: {exc}")
        for key, registry, default in (
            ("llm_provider", LLM_REGISTRY, "claude"),
            ("delivery_platform", DELIVERY_REGISTRY, "slack"),
            ("store", STORE_REGISTRY, "sqlite"),
        ):
            if any(problem.startswith(f"{key}:") for problem in problems):
                continue  # the schema already reported this key
            name = resolved.get(key, default)
            try:
                registry.get(name)
            except AdapterNotFoundError as exc:
                problems.append(f"{key}: {exc}")
        if not any(problem.startswith("alerts") for problem in problems):
            platform = resolved.get("alerts", {}).get("delivery_platform")
            try:
                if platform is not None:
                    DELIVERY_REGISTRY.get(platform)
            except AdapterNotFoundError as exc:
                problems.append(f"alerts.delivery_platform: {exc}")

    if resolved is not None and not problems:
        from .article_text import missing_extra

        if extra_problem := missing_extra(resolved):
            problems.append(extra_problem)
        from .video import missing_extra as video_missing_extra

        if video_problem := video_missing_extra(resolved):
            problems.append(video_problem)

    if problems:
        click.echo(f"✗ {len(problems)} problem(s) in {path or 'config.json'}:")
        for problem in problems:
            click.echo(f"  - {problem}")
        raise SystemExit(1)

    # A ConfigError without a configuration always carries a problem, so this
    # is unreachable; it narrows the type for mypy.
    if resolved is None:  # pragma: no cover
        raise SystemExit(1)

    click.echo(f"✓ {path or 'defaults'} is valid.")

    from .profile import resolve_profile

    profile, profile_warnings = resolve_profile(resolved)
    for warning in profile_warnings:
        click.echo(f"! {warning}")
    if profile:
        described = ", ".join(sorted(profile))
        click.echo(f"\nReader profile: {described}.")
    else:
        click.echo("\nNo reader profile: articles are judged for general interest.")
    if resolved.get("stakes"):
        from .alerts import alert_limit, alert_platform
        from .stakes import resolve_stakes

        watched, ended = resolve_stakes(resolved)
        click.echo(f"\nStakes watched: {len(watched)}.")
        for stake in watched:
            until = f", until {stake.until.isoformat()}" if stake.until else ""
            click.echo(f"  {stake.name}{until}")
        for message in ended:
            click.echo(f"! {message}")
        if limit := alert_limit(resolved):
            click.echo(
                f"Alerts: at most {limit} in 24 hours, to {alert_platform(resolved)}."
            )
        else:
            click.echo("Alerts: off. Every impact waits for the digest.")
    from .cost import currency_of, model_prices, unpriced_models

    if "prices" in resolved:
        click.echo(
            f"\nPrices ({currency_of(resolved)}): "
            f"{len(model_prices(resolved))} model(s) priced."
        )
        for name in unpriced_models(resolved):
            click.echo(
                f"! {name} has no price in prices.models: its cost is not stated."
            )
    else:
        click.echo(
            "\nNo prices: runs report tokens, not cost. "
            "Set prices to have each run state its cost."
        )
    if resolved.get("delivery_schedule", "daily") != "daily":
        click.echo(f"\n{_schedule_summary(resolved)}")
    click.echo("\nEnvironment variables this configuration requires:")
    for target, variables in required_credentials(resolved).items():
        if variables:
            for variable in variables:
                state = "set" if os.environ.get(variable) else "NOT SET"
                click.echo(f"  {target:<24} {variable:<28} [{state}]")
        else:
            click.echo(f"  {target:<24} (none)")
    from .article_text import SUBSTACK_ENV

    state = "set" if os.environ.get(SUBSTACK_ENV) else "not set"
    click.echo(
        f"  {'optional':<24} {SUBSTACK_ENV:<28} [{state}] "
        "— your Substack login, to read paid posts in full"
    )
    click.echo("\nValues are never read or displayed — only whether each name is set.")


def _schedule_summary(config: dict[str, Any]) -> str:
    """The schedule and when its next delivery is, for ``check`` (ADR-0025).

    Read from the SQLite store's file without opening it for writing, so
    ``check`` creates nothing; another store's history is not read.
    """
    from datetime import datetime, timezone

    from .schedule import (
        due_time,
        is_due,
        latest_boundary,
        next_boundary,
        schedule_of,
    )
    from .store.base import StoreError
    from .store.sqlite import default_store_path, read_last_delivery

    schedule = schedule_of(config)
    when = {
        "once-daily": "one digest a day",
        "weekly": f"every {config.get('delivery_weekday', 'monday').capitalize()}",
        "monthly": f"on day {config.get('delivery_day', 1)} of every month",
    }[schedule]
    hour = config.get("delivery_hour", 0) if schedule == "once-daily" else 0
    lines = [f"Delivery schedule: {schedule}, {when}, at {hour:02}:00 UTC."]
    now = datetime.now(timezone.utc)
    if config.get("store", "sqlite") != "sqlite":
        lines.append(
            f"Next delivery: {due_time(config, next_boundary(config, now))}, unless "
            "the store's history says one is due sooner."
        )
        return "\n".join(lines)
    path = config.get("store_path") or default_store_path()
    try:
        last = read_last_delivery(path)
    except StoreError as exc:
        lines.append(f"Next delivery: unknown — {exc}")
        return "\n".join(lines)
    if last is None:
        lines.append("Next delivery: the next run (nothing has been delivered yet).")
    elif is_due(config, last, now):
        lines.append(
            f"Next delivery: the next run (due since "
            f"{due_time(config, latest_boundary(config, now))}; "
            f"last delivered {last:%Y-%m-%d})."
        )
    else:
        lines.append(
            f"Next delivery: {due_time(config, next_boundary(config, now))} "
            f"(last delivered {last:%Y-%m-%d})."
        )
    return "\n".join(lines)


@cli.command()
@click.option("--config", default=None, help="Path to config file.")
@click.option(
    "--since", default="30d", help="How far back to report: 7d, 2w, 3m. Default 30d."
)
@click.option(
    "--with-text",
    is_flag=True,
    help="Show each article's stored text below its summary.",
)
def report(config: str | None, since: str, with_text: bool) -> None:
    """Report what was delivered over a past period.

    Reads stored history only: no source is contacted and no digest is
    delivered.  The Markdown report is printed to stdout, so it pipes into a
    file or a pager (ADR-0012).

    An empty period is a successful answer, not a failure — "nothing was
    delivered" is information, and exiting non-zero would make an honest result
    indistinguishable from a broken run.
    """
    from .config import ConfigError, load_config
    from .plugins import AdapterNotFoundError
    from .report.build import InvalidPeriodError, build_report, parse_period
    from .report.render import render_markdown
    from .store.base import StoreError

    path = config or os.environ.get("DAILYSCOUT_CONFIG") or None

    try:
        window = parse_period(since)
    except InvalidPeriodError as exc:
        raise click.ClickException(str(exc)) from None

    try:
        resolved = load_config(path)
    except ConfigError as exc:
        raise click.ClickException(str(exc)) from None
    except json.JSONDecodeError as exc:
        raise click.ClickException(
            f"{path or 'config.json'} is not valid JSON: {exc}"
        ) from None

    try:
        articles, period, undelivered = build_report(resolved, window)
    except (StoreError, AdapterNotFoundError) as exc:
        # Naming the store matters: an unreadable store must not be mistaken
        # for a period in which nothing happened.
        raise click.ClickException(str(exc)) from None

    click.echo(
        render_markdown(articles, period, undelivered, with_text=with_text), nl=False
    )


@cli.command()
@click.option("--config", default=None, help="Path to config file.")
@click.option(
    "--since", default="30d", help="How far back to cost: 7d, 2w, 3m. Default 30d."
)
def cost(config: str | None, since: str) -> None:
    """Show what Daily Scout cost over a past period, at your prices.

    Reads the usage ledger only: tokens kept by run, kb build and kb ask,
    costed at the prices configured now (ADR-0026). An empty period is a
    successful answer.
    """
    from .config import ConfigError, load_config
    from .cost import period_cost
    from .plugins import AdapterNotFoundError
    from .report.build import InvalidPeriodError, parse_period
    from .store.base import StoreError

    path = config or os.environ.get("DAILYSCOUT_CONFIG") or None
    try:
        window = parse_period(since)
    except InvalidPeriodError as exc:
        raise click.ClickException(str(exc)) from None
    try:
        resolved = load_config(path)
    except ConfigError as exc:
        raise click.ClickException(str(exc)) from None
    except json.JSONDecodeError as exc:
        raise click.ClickException(
            f"{path or 'config.json'} is not valid JSON: {exc}"
        ) from None
    try:
        text = period_cost(resolved, window)
    except (StoreError, AdapterNotFoundError, NotImplementedError) as exc:
        raise click.ClickException(str(exc)) from None
    click.echo(text, nl=False)


@cli.command()
@click.option("--stake", default=None, help="Only this stake, by its name.")
@click.option("--since", default="90d", help="How far back: 30d, 12w, 6m. Default 90d.")
@click.option(
    "--near-misses",
    is_flag=True,
    help="List the articles that seemed to concern a stake and were set aside.",
)
@click.option(
    "--format",
    "output",
    default="text",
    type=click.Choice(["text", "markdown"]),
    help="Plain text (default), or Markdown to keep.",
)
@click.option("--config", default=None, help="Path to config file.")
def impact(
    stake: str | None,
    since: str,
    near_misses: bool,
    output: str,
    config: str | None,
) -> None:
    """Show what has affected your stakes, and what was checked.

    Reads stored history only: no source is contacted, no model is called and
    nothing is written. A stake that has ended, or that you removed, can still
    be asked about by its name.
    """
    from .impact_report import main as impact_main
    from .report.build import InvalidPeriodError, parse_period

    try:
        window = parse_period(since)
    except InvalidPeriodError as exc:
        raise click.BadParameter(str(exc), param_hint="--since") from None
    config_path = config or os.environ.get("DAILYSCOUT_CONFIG") or None
    raise SystemExit(impact_main(window, stake, near_misses, output, config_path))


@cli.command()
@click.argument("url")
def discover(url: str) -> None:
    """Find the RSS or Atom feeds a page announces, as feed-file entries.

    Reads the page at URL once — a blog, a Substack publication or a YouTube
    channel — and prints the entries to add to your feed file. For an X
    profile, looks the account up once with X_BEARER_TOKEN and prints its
    x.accounts entry. Writes nothing (ADR-0027, ADR-0028).
    """
    from .discover import X_PAID_NOTE, DiscoverError, lookup_x_account, render, x_handle
    from .discover import discover as find_feeds

    handle = x_handle(url)
    try:
        entries = [lookup_x_account(handle)] if handle else find_feeds(url)
    except DiscoverError as exc:
        raise click.ClickException(str(exc)) from None
    click.echo(render(entries), nl=False)
    if handle:
        click.echo(X_PAID_NOTE, err=True)


@cli.group()
def prices() -> None:
    """Prices for the models you use, so each run states its cost."""


@prices.command(name="suggest")
@click.option("--config", default=None, help="Path to config file.")
def prices_suggest(config: str | None) -> None:
    """Suggest prices for your models from a community price list.

    Reads LiteLLM's public price list once and prints a prices block for the
    models in your configuration, to check and paste. Writes nothing, and no
    run ever reads the list (ADR-0029).
    """
    from .config import ConfigError, load_config
    from .price_list import PriceListError, read_price_list, render, suggest

    path = config or os.environ.get("DAILYSCOUT_CONFIG") or None
    try:
        resolved = load_config(path)
    except ConfigError as exc:
        raise click.ClickException(str(exc)) from None
    except json.JSONDecodeError as exc:
        raise click.ClickException(
            f"{path or 'config.json'} is not valid JSON: {exc}"
        ) from None
    try:
        price_list = read_price_list()
    except PriceListError as exc:
        raise click.ClickException(str(exc)) from None
    click.echo(render(suggest(resolved, price_list), resolved), nl=False)


@cli.group()
def kb() -> None:
    """Build, ask and serve the knowledge base of what has been delivered."""


@kb.command(name="build")
@click.option("--config", default=None, help="Path to config file.")
@click.option("--verbose", is_flag=True, help="Set log level to DEBUG.")
def kb_build(config: str | None, verbose: bool) -> None:
    """Build or update the knowledge base from delivered articles.

    Sends only articles not yet extracted to the model, then writes every page
    from what is stored. Never run by ``dailyscout run``; schedule it yourself.
    """
    from .kb.build import main as kb_main

    config_path = config or os.environ.get("DAILYSCOUT_CONFIG") or None
    raise SystemExit(kb_main(config_path=config_path, verbose=verbose))


@kb.command(name="ask")
@click.argument("question")
@click.option(
    "--format",
    "output",
    default="text",
    type=click.Choice(["text", "markdown"]),
    help="Plain text (default), or Markdown to keep the answer.",
)
@click.option("--config", default=None, help="Path to config file.")
@click.option("--verbose", is_flag=True, help="Set log level to DEBUG.")
def kb_ask(question: str, output: str, config: str | None, verbose: bool) -> None:
    """Answer QUESTION from the knowledge base, citing its articles.

    Plans the search with one small call (unless kb_ask_plan is false),
    selects the stored articles that match, and asks the model once, from
    those alone. Every sentence shown cites an article.
    """
    from .kb.ask import main as ask_main

    config_path = config or os.environ.get("DAILYSCOUT_CONFIG") or None
    raise SystemExit(
        ask_main(
            question=question, config_path=config_path, verbose=verbose, output=output
        )
    )


@kb.command(name="trends")
@click.option(
    "--since",
    default="90d",
    help="The window to compare with the one before: 30d, 12w, 6m. Default 90d.",
)
@click.option(
    "--about", default=None, help="Count only the articles these words select."
)
@click.option(
    "--area",
    default=None,
    type=click.Choice(AREAS, case_sensitive=False),
    help="Count only the articles concerning this world area.",
)
@click.option(
    "--limit",
    default=15,
    type=click.IntRange(1, 100),
    help="Most topics and organisations to list, each. Default 15.",
)
@click.option("--config", default=None, help="Path to config file.")
@click.option("--verbose", is_flag=True, help="Set log level to DEBUG.")
def kb_trends(
    since: str,
    about: str | None,
    area: str | None,
    limit: int,
    config: str | None,
    verbose: bool,
) -> None:
    """Show which topics and organisations are rising in the knowledge base.

    Counts the articles naming each in the last window and in the one before,
    and lists what rose most, with its latest articles. Calls no model.
    """
    from .kb.trends import main as trends_main
    from .report.build import InvalidPeriodError, parse_period

    try:
        window = parse_period(since)
    except InvalidPeriodError as exc:
        raise click.BadParameter(str(exc), param_hint="--since") from None
    config_path = config or os.environ.get("DAILYSCOUT_CONFIG") or None
    raise SystemExit(
        trends_main(
            since=window,
            about=about,
            area=area,
            limit=limit,
            config_path=config_path,
            verbose=verbose,
        )
    )


@kb.command(name="serve")
@click.option("--config", default=None, help="Path to config file.")
@click.option("--verbose", is_flag=True, help="Set log level to DEBUG.")
def kb_serve(config: str | None, verbose: bool) -> None:
    """Serve the knowledge base to MCP clients over stdio, read-only.

    Offers search, read_page, trends and impact, which call no model, and ask.
    Needs the optional MCP SDK: pip install "dailyscout[mcp]".
    """
    from .kb.serve import main as serve_main

    config_path = config or os.environ.get("DAILYSCOUT_CONFIG") or None
    raise SystemExit(serve_main(config_path=config_path, verbose=verbose))


@cli.command(name="validate")
@click.option("--config", default=None, help="Path to config file.")
@click.pass_context
def validate(ctx: click.Context, config: str | None) -> None:
    """Alias for ``check``.

    Both names exist deliberately. ``check`` reads better in a pipeline and is
    the documented name; ``validate`` is what a user is as likely to guess, and
    is the name the original request asked for. One implementation, two ways in
    — cheaper than being right about which word someone types.
    """
    ctx.invoke(check, config=config)

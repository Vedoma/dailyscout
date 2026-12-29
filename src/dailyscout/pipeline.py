# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Core pipeline orchestration for Daily Scout."""

import json
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from .alerts import Alerts, alert_limit, alert_platform, digest_platform
from .article_text import add_article_text, add_substack_text, missing_extra
from .config import ConfigError, load_config
from .cost import cost_lines, month_spend, source_lines, source_prices
from .coverage import Look
from .delivery.base import DeliveryAdapter
from .helpers import error_name
from .impact import ImpactWatch, Telling, unsupported
from .llm.base import LLMAdapter
from .models import Briefing, NewsArticle
from .plugins import (
    AdapterNotFoundError,
    MissingCredentialError,
    create_delivery,
    create_llm,
    create_source,
    create_store,
)
from .profile import resolve_profile
from .safe_text import plain
from .schedule import (
    daily_title,
    due_time,
    is_due,
    is_scheduled,
    next_boundary,
    period_title,
    schedule_of,
)
from .scored import ScoredBefore
from .sources.base import SourceAdapter, source_checks
from .stakes import resolve_stakes
from .store.base import ArticleStore, StoreError
from .video import create_video_llm, watch_videos
from .video import missing_extra as video_missing_extra

logger = logging.getLogger(__name__)


def main(
    config_path: str | None = None,
    dry_run: bool = False,
    verbose: bool = False,
) -> int:
    """Run the full fetch → filter → summarise → deliver pipeline.

    Orchestrates the four pipeline stages:

    1. **Fetch** — pull articles from configured RSS sources.
    2. **Filter** — score and categorize via the selected LLM adapter.
    3. **Summarize** — generate concise summaries for top-N articles.
    4. **Deliver** — format and send the digest to the configured platform.

    Args:
        config_path: Path to config file.  ``None`` falls through to
            :func:`~dailyscout.config.load_config` default resolution.
        dry_run: If ``True``, skip delivery and print filtered results to
            stdout instead.
        verbose: If ``True``, set log level to ``DEBUG``.

    Returns:
        ``0`` on success, ``1`` on failure (missing env vars, no articles,
        delivery error, etc.).
    """
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    # urllib3 logs the address of a request at DEBUG and in some warnings, and a
    # webhook's address is a secret (C7), so only its errors are logged.
    logging.getLogger("urllib3").setLevel(logging.ERROR)

    started = time.monotonic()
    logger.info("Starting Tech/Business News Digest Bot")
    logger.info(
        "Run time: %s UTC", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    )

    try:
        config = load_config(config_path)
    except ConfigError as exc:
        # Every problem, named, without a stack trace: the same report
        # `dailyscout check` gives, and nothing has been fetched yet.
        logger.error("%s", exc)
        return 1
    except json.JSONDecodeError as exc:
        logger.error("%s is not valid JSON: %s", config_path or "config.json", exc)
        return 1

    # Resolved here only to surface warnings, once per run; the prompt builders
    # resolve it again for themselves.
    for warning in resolve_profile(config)[1]:
        logger.warning("%s", warning)
    for ended in resolve_stakes(config)[1]:
        logger.warning("%s", ended)

    # Article text needs an optional extra; refuse before anything is fetched
    # rather than after scoring (ADR-0017, @AC-fulltext-6).
    if extra_problem := missing_extra(config) or video_missing_extra(config):
        logger.error("%s", extra_problem)
        return 1

    # Adapters are resolved before any network work, so a configuration error
    # fails fast rather than after a full fetch.  Delivery is skipped entirely
    # in a dry run, which is what lets one run without delivery credentials.
    try:
        source = create_source(config)
        llm = create_llm(config)
        delivery: DeliveryAdapter | None = None if dry_run else create_delivery(config)
        video_llm = create_video_llm(config)
        store = create_store(config)
        store.open(config)
    except (AdapterNotFoundError, MissingCredentialError, StoreError) as exc:
        logger.error("%s", exc)
        return 1
    except ImportError as exc:
        # A provider whose optional SDK is not installed. The adapter's own
        # message says which extra provides it.
        logger.error("%s", exc)
        return 1

    # Every schedule but daily keeps articles between runs; a store that
    # cannot would silently deliver nothing, so it is refused before fetching
    # (ADR-0025, @AC-schedule-10).
    # Keeping articles for the knowledge base needs a store that can keep them
    # (ADR-0031); refused before fetching, as a schedule is.
    if (
        config.get("kb_scope") == "kept"
        and not is_scheduled(config)
        and type(store).record_kept is ArticleStore.record_kept
    ):
        logger.error(
            "%s cannot keep articles for the knowledge base, which kb_scope "
            '"kept" needs. Use the sqlite store, or set kb_scope to "delivered".',
            type(store).__name__,
        )
        return 1

    if is_scheduled(config) and not store.supports_collection():
        logger.error(
            "%s cannot keep collected articles, which a %s delivery_schedule "
            "needs. Use the sqlite store, or set delivery_schedule to daily.",
            type(store).__name__,
            schedule_of(config),
        )
        return 1

    # With stakes, an adapter that cannot judge, keep or show impacts would drop
    # them in silence, so it is refused before fetching (ADR-0034, ADR-0035).
    watch = ImpactWatch.of(config, llm, store)
    if watch is not None:
        try:
            alerting = None if dry_run else _alert_delivery(config, delivery)
        except (AdapterNotFoundError, MissingCredentialError, ImportError) as exc:
            logger.error("alerts.delivery_platform: %s", exc)
            return 1
        for used in (delivery, alerting):
            if problem := unsupported(llm, store, used):
                logger.error("%s", problem)
                return 1
        watch.alerts = Alerts(config, alerting, store)
        watch.look = Look(
            store, datetime.now(timezone.utc), store.last_delivery_at(), not dry_run
        )
        _keep_prompts_out_of_the_log()

    run = _collect_and_deliver if is_scheduled(config) else _run
    try:
        code = run(config, source, llm, delivery, store, dry_run, video_llm, watch)
        # What could not be recorded was logged when it happened; the digest was
        # still delivered.
        return 1 if watch is not None and watch.failed else code
    finally:
        logger.info("Run finished in %d s", round(time.monotonic() - started))


def _alert_delivery(
    config: dict[str, Any], delivery: DeliveryAdapter | None
) -> DeliveryAdapter | None:
    """The adapter alerts go to: the digest's own unless they go elsewhere."""
    platform = alert_platform(config)
    if platform == digest_platform(config) or alert_limit(config) == 0:
        return delivery
    adapter: DeliveryAdapter = create_delivery(
        {**config, "delivery_platform": platform}
    )
    return adapter


def _run(
    config: dict[str, Any],
    source: SourceAdapter,
    llm: LLMAdapter,
    delivery: DeliveryAdapter | None,
    store: ArticleStore,
    dry_run: bool,
    video_llm: LLMAdapter | None = None,
    watch: ImpactWatch | None = None,
) -> int:
    """Fetch, score, summarise and deliver with adapters already built."""
    articles = _fetch(config, source, store, watch)
    if not articles:
        _judge_waiting(watch, config, llm, store, dry_run)
        return _without_stories("No articles found.", watch, delivery, store, config)

    before = len(articles)
    articles = [a for a in articles if not store.has_delivered(a.link)]
    if before != len(articles):
        logger.info("Skipping %d article(s) already delivered", before - len(articles))
    scored = ScoredBefore(config, store)
    articles = scored.drop(articles)
    if watch is not None:
        watch.seen = scored.seen
    if not articles:
        _judge_waiting(watch, config, llm, store, dry_run)
        return _without_stories(
            "No new articles since the last run.", watch, delivery, store, config
        )

    # With kb_scope "kept" the cut is wider, and the relevant articles past
    # the digest are kept for the knowledge base (ADR-0031). The adapters sort
    # by score before cutting, so the digest is the same articles either way.
    top_n: int = config.get("top_n_stories", 10)
    keeping = config.get("kb_scope") == "kept"
    scoring = config
    if keeping:
        scoring = {
            **config,
            "top_n_stories": top_n + config.get("collect_max_per_run", 30),
        }
    if watch is not None:
        # An impact's articles do not count towards the digest, and which they
        # are is known only after scoring, so the cut is made below (ADR-0034).
        scoring = {**config, "top_n_stories": len(articles)}
    kept: list[NewsArticle] = []
    telling: Telling | None = None

    # Usage is logged once the model work is over, however it ends (ADR-0020).
    try:
        filtered = llm.filter_and_categorize(articles, scoring)
        if watch is not None:
            _judge(watch, articles, dry_run)
        if not dry_run:
            scored.remember(articles)
        if watch is not None:
            telling = watch.telling(articles)
            room = top_n + (config.get("collect_max_per_run", 30) if keeping else 0)
            filtered = telling.stories(filtered)[:room]
        if keeping:
            filtered, kept = filtered[:top_n], filtered[top_n:]

        if dry_run and filtered:
            print(f"[dry-run] {len(filtered)} articles passed filtering:")
            for article in filtered:
                print(f"  [{plain(article.category)}] {plain(article.title)}")
            if keeping:
                print(
                    f"[dry-run] {len(kept)} more would be kept for the knowledge base."
                )
            return 0

        summarized: list[NewsArticle] = []
        if filtered and not dry_run:
            # Only now, for the articles that made the digest (ADR-0017).
            _add_text(filtered, config, video_llm, watch)
            summarized = llm.generate_summaries(filtered, config)
    finally:
        _log_usage(llm, config, store, "run")
        if video_llm is not None:
            _log_usage(video_llm, config, store, "run")

    if not filtered:
        reason = "No relevant articles after filtering."
        if _report_unscored(articles):
            reason = "No article could be scored."
        return _without_stories(reason, watch, delivery, store, config, telling)
    # Past this point dry_run is False, so delivery was assigned above.
    if delivery is None:  # pragma: no cover — unreachable; narrows type for mypy
        return 1
    if not _send(delivery, summarized, None, telling):
        return 1
    if not _record_sent(store, summarized, telling):
        return 1
    if kept:
        # After the digest is recorded, so a kept article can never be taken
        # for a delivered one. A failure costs the knowledge base, not the
        # digest, which is already out.
        try:
            store.record_kept(kept)
            logger.info(
                "Kept %d more relevant article(s) for the knowledge base", len(kept)
            )
        except StoreError as exc:
            logger.warning("%s", exc)
    _prune(store, config)
    store.close()

    logger.info("Done!")
    return 0


def _without_stories(
    reason: str,
    watch: ImpactWatch | None,
    delivery: DeliveryAdapter | None,
    store: ArticleStore,
    config: dict[str, Any],
    telling: Telling | None = None,
) -> int:
    """End a daily run that has no story to deliver.

    An impact the reader has not been told of still makes a digest.
    """
    if telling is None and watch is not None:
        telling = watch.telling()
    if watch is not None and not (telling is not None and telling.impacts):
        logger.info("%s", reason)
        return _quiet(watch, delivery, store, config)
    if telling is None or not telling.impacts:
        logger.warning("%s Exiting.", reason)
        return 1
    if delivery is None:  # a dry run, which has printed the impacts
        return 0
    logger.info("%s The digest holds only impacts on your stakes.", reason)
    if not _send(delivery, [], None, telling) or not _record_sent(store, [], telling):
        return 1
    _prune(store, config)
    store.close()
    logger.info("Done!")
    return 0


def _quiet(
    watch: ImpactWatch,
    delivery: DeliveryAdapter | None,
    store: ArticleStore,
    config: dict[str, Any],
) -> int:
    """Say what was checked when a digest is due and there is nothing for it.

    So the reader hears from Daily Scout every period, and silence means that it
    did not run (ADR-0036). A period it could not check is never called quiet,
    is always reported, and fails the run (``@AC-coverage-3``).
    """
    assert watch.look is not None  # nosec B101 - set with the watch; narrows the type
    heading, text, looked = watch.look.note(datetime.now().date())
    code = 0 if looked else 1
    wanted = config.get("quiet_note", True) or not looked
    if delivery is None:
        print(f"[dry-run] {heading if wanted else 'Nothing new, and no note of it'}.")
        return code
    if wanted:
        message = delivery.format_briefing(Briefing(heading, coverage=text))
        if not delivery.deliver(message):
            return 1
    if not _record_sent(store, [], None):
        return 1
    logger.info("There was nothing to put in a digest.")
    _prune(store, config)
    store.close()
    return code


def _send(
    delivery: DeliveryAdapter,
    articles: list[NewsArticle],
    title: str | None,
    telling: Telling | None,
) -> bool:
    """Format and deliver a digest, headed by the day unless *title* is given.

    With stakes it is a briefing that opens with the impacts (ADR-0035);
    without, the adapter is called as it always was.
    """
    if telling is not None:
        heading = title or daily_title(datetime.now().date())
        message = delivery.format_briefing(
            Briefing(heading, telling.impacts, articles, telling.note)
        )
    elif title is None:
        message = delivery.format_message(articles)
    else:
        message = delivery.format_period_message(articles, title)
    return delivery.deliver(message)


def _record_sent(
    store: ArticleStore,
    articles: list[NewsArticle],
    telling: Telling | None,
    at: datetime | None = None,
) -> bool:
    """Record a digest the destination has accepted; ``False`` if that fails.

    Recorded only now: "seen" means delivered, never merely fetched, so a
    failed delivery cannot silently lose stories nobody read (@AC-memory-2),
    or an impact nobody was told of (ADR-0035).
    """
    reports = telling.reports if telling is not None else []
    try:
        if telling is not None and telling.impacts:
            ids = [i.id for i in telling.impacts if i.id is not None]
            store.record_told(ids, "digest", reports, at)
        if articles:
            store.record_delivery(articles)
        elif store.supports_collection():
            # A digest of impacts alone also closes its period (ADR-0025).
            store.record_empty_delivery(at)
    except StoreError as exc:
        # The digest is already out, so this cannot be undone - only made
        # loud. Without a record the next run will send these articles again,
        # and the person running it should know why (@AC-memory-8).
        logger.error(
            "The digest was delivered, but could not be recorded: %s. "
            "The next run may deliver these %d article(s) again.",
            exc,
            len(articles) + len(reports),
        )
        return False
    if telling is not None and telling.impacts:
        logger.info(
            "Told %d impact(s) on your stakes; %d wait for the next digest",
            len(telling.impacts),
            telling.waiting,
        )
    return True


def _collect_and_deliver(
    config: dict[str, Any],
    source: SourceAdapter,
    llm: LLMAdapter,
    delivery: DeliveryAdapter | None,
    store: ArticleStore,
    dry_run: bool,
    video_llm: LLMAdapter | None = None,
    watch: ImpactWatch | None = None,
) -> int:
    """A run on any schedule but daily: collect, then deliver if one is due.

    Every run collects what is new and relevant (``@AC-schedule-2``). The run
    that finds a delivery due delivers the period's best articles; the rest
    stay collected, for reports, and never reach a later digest (ADR-0025).
    """
    now = datetime.now(timezone.utc)
    last = store.last_delivery_at()
    due = is_due(config, last, now)
    articles = _fetch(config, source, store, watch)
    if not articles:
        logger.warning("No articles found.")

    before = len(articles)
    articles = [
        a
        for a in articles
        if not store.has_delivered(a.link) and not store.has_collected(a.link)
    ]
    if before != len(articles):
        logger.info(
            "Skipping %d article(s) already collected or delivered",
            before - len(articles),
        )
    scored = ScoredBefore(config, store)
    articles = scored.drop(articles)
    if watch is not None:
        watch.seen = scored.seen

    if articles:
        # The adapters' top-N cut keeps the collection bound instead.
        bound: int = config.get("collect_max_per_run", 30)
        collecting = {**config, "top_n_stories": bound}
        summarized: list[NewsArticle] = []
        try:
            filtered = llm.filter_and_categorize(articles, collecting)
            if watch is not None:
                _judge(watch, articles, dry_run, due)
            if not dry_run:
                scored.remember(articles)
            _report_unscored(articles)
            if dry_run:
                print(f"[dry-run] {len(filtered)} articles would be collected:")
                for article in filtered:
                    print(f"  [{plain(article.category)}] {plain(article.title)}")
                return 0
            if watch is not None:
                # Already told, so it is no story and needs no summary.
                filtered = watch.untold_articles(filtered)
            if filtered:
                _add_text(filtered, config, video_llm, watch)
                summarized = llm.generate_summaries(filtered, config)
        finally:
            _log_usage(llm, config, store, "run")
            if video_llm is not None:
                _log_usage(video_llm, config, store, "run")
        try:
            store.record_collection(summarized, at=now)
        except StoreError as exc:
            logger.error("%s", exc)
            return 1
        logger.info("Collected %d article(s)", len(summarized))
    elif dry_run:
        print("[dry-run] 0 articles would be collected.")
        _judge_waiting(watch, config, llm, store, dry_run, due)
        return 0
    else:
        logger.info("Nothing new to collect.")
        _judge_waiting(watch, config, llm, store, dry_run, due)

    if not due:
        logger.info(
            "Next %s delivery is due on %s.",
            schedule_of(config),
            due_time(config, next_boundary(config, now)),
        )
        _prune(store, config)
        store.close()
        return 0

    period = store.collected_since(last or datetime.min.replace(tzinfo=timezone.utc))
    telling = watch.telling(period) if watch is not None else None
    if telling is not None:
        period = telling.stories(period)
    if watch is not None and not period and not (telling and telling.impacts):
        return _quiet(watch, delivery, store, config)
    if not period and not (telling is not None and telling.impacts):
        # Closing the period keeps the next run from delivering a one-day
        # digest mid-period (@AC-schedule-8).
        try:
            store.record_empty_delivery(at=now)
        except StoreError as exc:
            logger.error("%s", exc)
            return 1
        logger.info("The period had nothing to deliver.")
        _prune(store, config)
        store.close()
        return 0

    if delivery is None:  # pragma: no cover — dry runs returned above
        return 1
    top_n: int = config.get("top_n_stories", 10)
    picked = period[:top_n]
    title = period_title(config, (last or now).date(), now.date())
    if not _send(delivery, picked, title, telling):
        # Nothing is recorded, so the next run delivers this period again
        # with whatever it collects meanwhile (@AC-schedule-7).
        return 1
    if not _record_sent(store, picked, telling, now):
        return 1
    logger.info(
        "Delivered %d of %d article(s) collected in the period.",
        len(picked),
        len(period),
    )
    _prune(store, config)
    store.close()
    logger.info("Done!")
    return 0


def _keep_prompts_out_of_the_log() -> None:
    """Keep ``--verbose`` from logging the reader's stakes.

    Provider SDKs log whole requests at DEBUG, and a prompt now describes
    private plans, while a scheduled run's log may be public. Only Daily
    Scout's own logger stays at DEBUG.
    """
    root = logging.getLogger()
    if root.level == logging.DEBUG:
        root.setLevel(logging.INFO)
        logging.getLogger(__name__.rpartition(".")[0]).setLevel(logging.DEBUG)
        logger.info(
            "Other libraries' debug output is off, because it would include your stakes."
        )


def _add_text(
    articles: list[NewsArticle],
    config: dict[str, Any],
    video_llm: LLMAdapter | None,
    watch: ImpactWatch | None,
) -> None:
    """Give the summariser each article's own text, where it can be had.

    The reader's login replaces a paid post's preview (ADR-0027), a video is
    watched, and a page is read when ``fetch_article_text`` is on (ADR-0017).
    A page already sought for judging impact is not asked for again.
    """
    sought = watch.text_sought if watch is not None else set()
    unread = [a for a in articles if id(a) not in sought]
    add_substack_text(unread, config)
    watch_videos(articles, config, video_llm)
    if config.get("fetch_article_text"):
        add_article_text(unread, config)


def _judge(
    watch: ImpactWatch,
    articles: list[NewsArticle],
    dry_run: bool,
    digest_due: bool = True,
) -> None:
    """Judge impact on the stakes, and send at once what may not wait.

    Alerts go out before anything else can fail (ADR-0035). A dry run prints
    what would be told, when and where, and records nothing (``@AC-alert-10``).
    """
    found = watch.judge(articles, datetime.now(timezone.utc), record=not dry_run)
    if watch.look is not None:
        if not watch.look.saw(articles, found, watch.seen):
            watch.failed = True
        if why := watch.look.blind:
            logger.error("Daily Scout could not check your stakes: %s.", why)
            watch.failed = True
    if not dry_run:
        if watch.alerts is not None:
            watch.alerts.send(watch, articles, digest_due)
        return
    print(f"[dry-run] {len(found.impacts)} impact(s) on your stakes:")
    for impact in found.impacts:
        level = impact.level if impact.confirmed else f"{impact.level}, unconfirmed"
        print(f"  [{level}] {plain(impact.stake)}: {plain(impact.effect)}")
    # "0 impacts" must not read as "nothing affects you" when it was not judged.
    if left := found.unjudged + found.over_limit:
        print(f"  {left} marked article(s) were not judged.")
    if watch.alerts is not None:
        watch.alerts.send(watch, articles, digest_due)
    rest = watch.telling(articles)
    when = "would open the digest" if digest_due else "would wait for the next digest"
    print(f"[dry-run] {len(rest.impacts) + rest.waiting} impact(s) {when}.")
    if rest.checked:
        print(f"[dry-run] {rest.checked}")


def _judge_waiting(
    watch: ImpactWatch | None,
    config: dict[str, Any],
    llm: LLMAdapter,
    store: ArticleStore,
    dry_run: bool,
    digest_due: bool = True,
) -> None:
    """Judge what an earlier run could not, when this one has nothing new.

    Usage is logged here, because no scoring follows to log it.
    """
    if watch is None:
        return
    _judge(watch, [], dry_run, digest_due)
    if llm.usage():
        _log_usage(llm, config, store, "run")


def _source_name(config: dict[str, Any]) -> str:
    name = config.get("source", "rss")
    return name if isinstance(name, str) else "combined"


def _fetch(
    config: dict[str, Any],
    source: SourceAdapter,
    store: ArticleStore,
    watch: ImpactWatch | None = None,
) -> list[NewsArticle]:
    """Fetch with each paid source bounded by its budget, and keep its usage.

    Sources are named only as configuration keys: ``<name>.monthly_budget``
    and ``prices.sources.<name>`` (ADR-0028). A source's month-to-date spend
    comes from the usage ledger, at today's prices.

    With stakes, what answered is noted as well, and a source that raises is
    reported as not answering instead of ending the run (ADR-0036).
    """
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    parts = source.parts(_source_name(config))
    for name, part in parts:
        settings = config.get(name)
        budget = settings.get("monthly_budget") if isinstance(settings, dict) else None
        remaining = None
        if budget is not None:
            try:
                spent = month_spend(store.usage_between(month_start, now), name, config)
            except Exception as exc:  # noqa: BLE001 - a budget falls back, never fails
                logger.warning(
                    "Cannot read this month's spend for %s (%s); its per-run bound "
                    "still applies, but not its monthly budget.",
                    name,
                    exc,
                )
                spent = 0.0
            remaining = max(0.0, budget - spent)
        part.set_budget(remaining, source_prices(config, name))

    if watch is None or watch.look is None:
        articles = source.fetch(config)
    else:
        error = None
        try:
            articles = source.fetch(config)
        except Exception as exc:  # noqa: BLE001 - the reader is told, below
            logger.error("The source failed: %s", error_name(exc))
            articles, error = [], exc
        checks = source_checks(_source_name(config), source, articles, error)
        watch.look.fetched(articles, checks)

    for name, part in parts:
        units = part.usage()
        for line in source_lines(name, units, config):
            logger.info("%s", line)
        if units:
            try:
                store.record_source_usage("run", name, units)
            except Exception as exc:  # noqa: BLE001 - housekeeping, like model usage
                logger.warning("Could not keep %s's usage: %s", name, exc)
    return articles


def _report_unscored(articles: list[NewsArticle]) -> bool:
    """Log an error when the model scored none of *articles*, and say whether.

    A retired model, a wrong key or an outage leaves every article without a
    score. That is a failure to look, not a day without relevant news.
    """
    if any(article.category is not None for article in articles):
        return False
    logger.error(
        "The model scored none of the %d new article(s), so none could be judged. "
        "The errors above say why; check that the configured model is still served.",
        len(articles),
    )
    return True


def _log_usage(
    llm: LLMAdapter,
    config: dict[str, Any] | None = None,
    store: ArticleStore | None = None,
    command: str | None = None,
) -> None:
    """Log what the model work used, per model (ADR-0020, ``@AC-usage-1``).

    With *config*, also what it cost at the reader's prices; with *store* and
    *command*, keep it in the usage ledger (ADR-0026). Keeping it is
    housekeeping: a failure is a warning, never a failed run (``@AC-cost-6``).
    """
    usage = llm.usage()
    if not usage:
        logger.info("LLM usage: not reported by this provider")
        return
    if store is not None and command is not None:
        try:
            store.record_usage(command, dict(usage))
        except Exception as exc:  # noqa: BLE001 - see docstring
            logger.warning("Could not keep this %s's usage: %s", command, exc)
    for model, used in usage.items():
        line = (
            f"LLM usage: {model} — {used.calls} call(s), "
            f"{used.input_tokens:,} input / {used.output_tokens:,} output tokens"
        )
        if used.calls_without_counts:
            line += f" (no counts for {used.calls_without_counts} call(s))"
        logger.info("%s", line)
    if config is not None:
        for line in cost_lines(usage, config):
            logger.info("%s", line)


def _prune(store: Any, config: dict) -> None:
    """Drop history past the retention bound.

    Housekeeping must never cost the user their digest (``@AC-memory-7``), so a
    pruning failure is logged and swallowed — the digest has already been
    delivered by this point.
    """
    days = config.get("retention_days", 365)
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    try:
        removed = store.prune(cutoff)
    except Exception as exc:  # noqa: BLE001 - see docstring
        logger.warning("Could not prune stored history: %s", exc)
        return
    if removed:
        logger.info("Pruned %d record(s) older than %d days", removed, days)

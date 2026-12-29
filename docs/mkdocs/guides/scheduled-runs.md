# Scheduled runs

Daily Scout is a one-shot command. Running it daily is a matter of scheduling it — and,
since v0.5.0, of **keeping its store between runs**.

## Why the store matters

The store records what has already been delivered, so a later run skips it. Point two runs
at different stores, or lose it between runs, and every run re-delivers the same articles —
the exact behaviour memory was added to remove.

The store is a single SQLite file. Back it up by copying it; reset by deleting it. A deleted
store is not corruption: the next run re-delivers recent articles once and carries on.

```json
{
  "store_path": "/var/lib/dailyscout/articles.db",
  "retention_days": 365
}
```

`store_path` defaults to `$XDG_DATA_HOME/dailyscout/articles.db`, or
`~/.local/share/dailyscout/articles.db`. `retention_days` defaults to 365; history older than
that is pruned automatically after a successful run.

## Weekly or monthly delivery

<figure class="ds-figure" markdown="span">
  [![Daily, each run sends a digest. Weekly, runs collect relevant articles until the delivery day; a missed Monday run is delivered by Tuesday's run](../assets/diagrams/schedule.svg#only-light)](../assets/diagrams/schedule.svg)
  [![Daily, each run sends a digest. Weekly, runs collect relevant articles until the delivery day; a missed Monday run is delivered by Tuesday's run](../assets/diagrams/schedule-dark.svg#only-dark)](../assets/diagrams/schedule-dark.svg)
</figure>

Keep running Daily Scout **every day**, even if you want your news weekly or monthly. Set
`delivery_schedule` and every run collects; the first run on or after the delivery day sends
the period's best articles:

```json
{
  "delivery_schedule": "monthly",
  "delivery_day": 1,
  "top_n_stories": 30
}
```

One daily cron entry, like the one below, serves every schedule. A run that misses the
delivery day delivers on the next run instead. `dailyscout check` shows when the next
delivery is. See [Delivery schedule](../reference/configuration.md#delivery-schedule).

Keep `retention_days` longer than your schedule's period, so a monthly report can see the
whole month.

## One digest a day, with alerts in between

To be told soon after something directly affects one of your
[stakes](../reference/configuration.md#all-configuration-keys), run Daily Scout every hour
and keep one digest a day:

```json
{
  "delivery_schedule": "once-daily",
  "delivery_hour": 7
}
```

```cron
5 * * * * cd /opt/dailyscout && /opt/dailyscout/.venv/bin/dailyscout run --config config.json >> /var/log/dailyscout.log 2>&1
```

The hour is in UTC. Do not run more often than hourly, out of courtesy to the publishers
whose feeds you read.

## cron

```cron
0 7 * * * cd /opt/dailyscout && /opt/dailyscout/.venv/bin/dailyscout run --config config.json >> /var/log/dailyscout.log 2>&1
```

cron runs with a minimal environment, so credentials must be set explicitly — in the crontab,
or by sourcing a file the cron user can read and nobody else can:

```cron
0 7 * * * . /etc/dailyscout/env && cd /opt/dailyscout && ...
```

To keep a [knowledge base](knowledge-base.md), add `dailyscout kb build` after the run, for
example `... run --config config.json && .venv/bin/dailyscout kb build --config config.json`.

Validate before scheduling. `dailyscout check` makes no network call and no LLM call, so it
costs nothing to run first:

```bash
dailyscout check --config config.json
```

## Docker

Mount a volume on `/data`, where the image keeps the store, or it disappears with the
container:

```bash
docker run --rm \
  -v /etc/dailyscout/config.json:/app/config.json:ro \
  -v dailyscout-data:/data \
  -e ANTHROPIC_API_KEY \
  -e SLACK_WEBHOOK_URL \
  ghcr.io/vedoma/dailyscout:latest run --config /app/config.json
```

No `store_path` is needed. The container runs as uid `10001`; see
[Docker deployment](docker-deployment.md#your-data-lives-on-a-volume) for bind mounts and
for a volume an earlier, root-run image wrote.

## systemd timer

Preferable to cron where available: real logs, and no surprises about the environment.

```ini
# /etc/systemd/system/dailyscout.service
[Unit]
Description=Daily Scout digest

[Service]
Type=oneshot
EnvironmentFile=/etc/dailyscout/env
WorkingDirectory=/opt/dailyscout
ExecStart=/opt/dailyscout/.venv/bin/dailyscout run --config config.json
```

```ini
# /etc/systemd/system/dailyscout.timer
[Unit]
Description=Run Daily Scout daily

[Timer]
OnCalendar=*-*-* 07:00:00
Persistent=true

[Install]
WantedBy=timers.target
```

`Persistent=true` matters: if the machine was off at 07:00, the run happens at next boot
rather than being skipped.

## GitHub Actions

A working workflow ships as
[`.github/workflows/daily-digest.yml.example`](https://github.com/Vedoma/dailyscout/blob/main/.github/workflows/daily-digest.yml.example).
Rename it to activate — it is inert by default so that forking this repository does not start
sending digests to somebody's Slack.

It caches the store between runs, which works but has two honest caveats: a cache entry
unused for 7 days is evicted, and a restored cache can be stale. For a deployment where that
matters, use a self-hosted runner with a real volume.

## Do not run two at once

Concurrent runs against one store are not supported (ADR-0011). If you schedule more than one
job, serialise them — the shipped workflow uses a `concurrency` group for exactly this.

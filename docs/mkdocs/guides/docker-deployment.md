# Docker Deployment

Daily Scout publishes multi-arch Docker images (`linux/amd64` + `linux/arm64`)
to two registries on every release:

| Registry | Image |
|----------|-------|
| GitHub Container Registry | `ghcr.io/vedoma/dailyscout` |
| Docker Hub | `vedoma/dailyscout` |

## Quick Start

```bash
# Pull the latest release
docker pull ghcr.io/vedoma/dailyscout:latest

# Run with minimal configuration
docker run --rm \
  -e ANTHROPIC_API_KEY="sk-ant-..." \
  -e SLACK_WEBHOOK_URL="https://hooks.slack.com/..." \
  -v ./config.json:/app/config.json:ro \
  ghcr.io/vedoma/dailyscout:latest
```

## Configuration

The container expects two things:

1. **Environment variables** for secrets (API keys, webhook URLs)
2. **A config file** mounted at `/app/config.json`

Copy `config.example.json` from the repository, edit it, and mount it
into the container. See the
[configuration reference](../reference/) for all available options.

### Environment Variables

Pass the variables required by your chosen LLM provider and delivery platform:

| Variable | Required when |
|----------|---------------|
| `ANTHROPIC_API_KEY` | `llm_provider=claude` (default) |
| `OPENAI_API_KEY` | `llm_provider=openai` |
| `GOOGLE_API_KEY` | `llm_provider=gemini` |
| `SLACK_WEBHOOK_URL` | `delivery_platform=slack` (default) |
| `TEAMS_WEBHOOK_URL` | `delivery_platform=teams` |
| `GOOGLE_CHAT_WEBHOOK_URL` | `delivery_platform=googlechat` |
| `EMAIL_SMTP_HOST`, `EMAIL_USERNAME`, `EMAIL_PASSWORD`, `EMAIL_FROM`, `EMAIL_TO` | `delivery_platform=email` |
| `X_BEARER_TOKEN` | `x` among the sources ([how](sources.md#x)) |
| `SUBSTACK_SID` | optional: to read paid Substack posts in full ([how](sources.md#substack)) |

`dailyscout check` lists the variables your configuration needs.

!!! note "The image installs no extras"
    The image contains the core package only, so it runs the Claude adapter and every
    delivery platform. OpenAI, Gemini and LiteLLM, summaries from the article's own page,
    paid Substack posts and YouTube video analysis need extras the image does not install,
    and Daily Scout names the missing one: `dailyscout check` for article text and video,
    the run itself for a provider. Build your own image with them, or run Daily Scout from
    a clone with `uv sync --extra …`.

### Custom Feeds

To use a custom feeds file, mount it and reference it in your config:

```bash
docker run --rm \
  -e ANTHROPIC_API_KEY="sk-ant-..." \
  -e SLACK_WEBHOOK_URL="https://hooks.slack.com/..." \
  -v ./config.json:/app/config.json:ro \
  -v ./my-feeds.json:/app/feeds/custom.json:ro \
  ghcr.io/vedoma/dailyscout:latest
```

Set `"feed_path": "/app/feeds/custom.json"` in your `config.json`.

## Scheduling with Cron

Daily Scout runs once and exits. Use cron (or systemd timers) to schedule
recurring digests.

### Host cron

```cron
# Run at 08:00 UTC every weekday
0 8 * * 1-5  docker run --rm \
  --env-file /opt/dailyscout/.env \
  -v /opt/dailyscout/config.json:/app/config.json:ro \
  ghcr.io/vedoma/dailyscout:latest
```

Store secrets in an env file (`--env-file`) rather than passing them inline.

### Docker Compose

```yaml
services:
  dailyscout:
    image: ghcr.io/vedoma/dailyscout:latest
    env_file: .env
    volumes:
      - ./config.json:/app/config.json:ro
    # No restart policy — the container runs once and exits.
    # Use an external scheduler (cron, systemd timer) to trigger runs.
```

Run manually or from cron:

```bash
docker compose run --rm dailyscout
```

## Pinning Versions

Use explicit version tags in production to avoid unexpected changes:

```bash
# Exact version
docker pull ghcr.io/vedoma/dailyscout:0.4.0

# Major.minor (receives patch updates)
docker pull ghcr.io/vedoma/dailyscout:0.4
```

The `latest` tag always points to the most recent release.

## Building from Source

To build the image locally:

```bash
git clone https://github.com/vedoma/dailyscout.git
cd dailyscout
docker build -t dailyscout:local .
```

The Dockerfile uses a multi-stage build. The builder stage installs the runtime
dependencies exactly as `uv.lock` pins them, refusing any whose hash doesn't match, then
builds and adds the Daily Scout wheel without resolving anything further. The runtime
stage copies the result into a slim `python:3.12-slim` base image. The base image and
the `uv` used to build are pinned by digest, so the same commit builds the same image.

## Dry Run

Test your configuration without sending a real digest:

```bash
docker run --rm \
  -e ANTHROPIC_API_KEY="sk-ant-..." \
  -v ./config.json:/app/config.json:ro \
  ghcr.io/vedoma/dailyscout:latest \
  run --dry-run --config /app/config.json
```

This fetches and filters articles but skips delivery, printing results
to stdout instead.

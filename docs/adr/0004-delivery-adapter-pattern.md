# ADR-0004: Delivery Adapter Pattern and Platform Selection

## Status

accepted

## Context

Daily Scout needs to deliver curated digests to multiple platforms because different users and
organisations use different communication tools:

- **Slack** — team messaging with Block Kit rich formatting and Incoming Webhooks
- **Microsoft Teams** — enterprise messaging with Adaptive Cards webhook format
- **Google Chat** — Google Workspace messaging with simple webhook JSON
- **Email** — universal delivery via SMTP with plain text and HTML parts

Phase 0 introduced `DeliveryAdapter` as an abstract base class with two methods:
`format_message` and `deliver`. `SlackAdapter` is the only implementation. The pipeline
hardcodes `SlackAdapter` — we need a convention for selecting the adapter at runtime without
coupling `pipeline.py` to every delivery module.

## Decision

**Config-based dispatch**: a `_build_delivery_adapter(config)` factory function in `pipeline.py`
reads `config["delivery_platform"]` (default `"slack"`) and returns the appropriate adapter.
This mirrors the existing `_build_llm_adapter()` pattern introduced in ADR-0003.

### Config-based dispatch

```python
# config.json
{ "delivery_platform": "slack" }   # or "teams", "googlechat", "email"
```

```python
# pipeline.py (pseudocode)
platform = config.get("delivery_platform", "slack")
if platform == "teams":
    delivery = TeamsAdapter(webhook_url=os.environ["TEAMS_WEBHOOK_URL"])
elif platform == "googlechat":
    delivery = GoogleChatAdapter(webhook_url=os.environ["GOOGLE_CHAT_WEBHOOK_URL"])
elif platform == "email":
    delivery = EmailAdapter.from_env()
else:
    delivery = SlackAdapter(webhook_url=os.environ["SLACK_WEBHOOK_URL"])
```

`"slack"` is the default when `delivery_platform` is not set, preserving full
backwards-compatibility with existing `config.json` files.

### Adapters

| Platform | Adapter | Auth mechanism | Format |
|----------|---------|----------------|--------|
| Slack | `SlackAdapter` | `SLACK_WEBHOOK_URL` | Block Kit JSON |
| Microsoft Teams | `TeamsAdapter` | `TEAMS_WEBHOOK_URL` | Adaptive Card JSON |
| Google Chat | `GoogleChatAdapter` | `GOOGLE_CHAT_WEBHOOK_URL` | Simple `{"text": ...}` JSON |
| Email | `EmailAdapter` | `EMAIL_*` env vars + SMTP | MIMEMultipart (text + HTML) |

All adapters use only stdlib or already-declared runtime dependencies (`requests`, `smtplib`).
No new optional extras are needed.

## Consequences

### Positive

- **Zero coupling**: `pipeline.py` does not import any adapter at module level; imports are
  deferred inside the factory — same pattern as `_build_llm_adapter()`.
- **Backwards-compatible**: existing deployments with `SLACK_WEBHOOK_URL` need no config changes.
- **Easy to extend**: adding a platform is a two-file change (new adapter + one `if` branch).
- **No new dependencies**: Slack/Teams/Google Chat use `requests` (already a runtime dep);
  Email uses `smtplib` / `email.mime` (stdlib).

### Negative

- `pipeline.py` grows by a few lines with each new platform.
- No runtime discoverability of available platforms (acceptable for now).

### Neutral

- The `DeliveryAdapter` ABC remains the authoritative contract.
- Platform-specific env vars are documented in `config.example.json`.

## References

- [ADR-0003: LLM Adapter Pattern](0003-llm-adapter-pattern.md)
- `src/dailyscout/delivery/base.py` — `DeliveryAdapter` ABC
- `src/dailyscout/delivery/slack.py` — Slack reference implementation

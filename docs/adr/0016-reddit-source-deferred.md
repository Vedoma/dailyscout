---
status: 'accepted'
date: 2026-11-28
decision-makers: [akei9]
---

# ADR-0016: No Built-in Reddit Source While Reddit's API Is Approval-Gated

## Status history

- 2026-11-28 - proposed by @akei9
- 2026-11-28 - accepted by @akei9 (#234)

## Context

Milestone M4 planned a Reddit source adapter as its third deliverable, so that one run could
draw on three source types. The milestone's risk register asked for Reddit's API terms to be
checked before the adapter was designed. This records what that check found.

**Unauthenticated access is closed.** Probed live on 2026-11-28 from a self-hosted
environment, with both a library user agent and a descriptive one:

| Endpoint | Result |
| --- | --- |
| `www.reddit.com/r/<sub>/top.json` | 403 |
| `www.reddit.com/r/<sub>/top/.rss` | 404 or 429 |
| `old.reddit.com/r/<sub>/top.json` | 302 to the blocked host |
| `oauth.reddit.com/r/<sub>/top` without a token | 403 |

**Authenticated access requires Reddit's approval.** Under Reddit's Responsible Builder
Policy (November 2025), self-service API keys ended: a new app or OAuth client needs manual
approval before it can call the Data API, reported to take weeks with no published service
level, and commercial use needs separate written approval. Credentials approved before the
policy keep working. These points come from several independent write-ups that agree on
them; Reddit publishes the policy itself but no approval timeline.

Daily Scout is self-hosted: every user supplies their own credentials (C7). A Reddit adapter
would therefore do nothing for a user until that user had applied to Reddit and been
approved, and it could not be exercised end to end by this project before shipping.

## Decision Drivers

- A built-in source should work for a new user who follows the documentation.
- What ships must be testable against the real service at least once (the HN and combined-
  source adapters were smoke-tested live).
- M4's value — more than one kind of source in a digest — should not depend on one vendor's
  approval queue.

## Considered Options

1. **Build an OAuth adapter anyway** (`REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`), for users
   who hold approved credentials. Workable for that minority, but untestable here, and for
   everyone else a source that fails on first use. *Rejected for now.*
2. **Scrape Reddit's HTML.** Against Reddit's terms and brittle. *Rejected.*
3. **Go through a third-party Reddit data reseller.** Adds a paid dependency and a second set
   of terms to a self-hosted tool. *Rejected.*
4. **No built-in Reddit source; leave the door open.** Anyone with approved credentials can
   ship one as a third-party package through the `dailyscout.sources` entry point, and it
   combines with the built-ins (ADR-0015). *Chosen.*

## Decision

Daily Scout does not ship a Reddit source while new access to Reddit's Data API requires
per-application approval. M4 drops the Reddit deliverable; its exit criterion becomes "one
run can draw on several source types — the built-in RSS and Hacker News, and any installed
third-party source — with each article carrying its source link".

Revisit when either holds: Reddit reopens self-service access for non-commercial use, or a
user with approved credentials asks for a built-in and can help test it.

## Consequences

### Positive

- No built-in source that fails for nearly every user on first run.
- M4 proceeds to full-article text, which benefits every source.

### Negative

- Reddit discussion — often where a story is first argued about — is not a built-in source.
- The milestone's original "three source types" exit criterion is narrowed.

### Neutral

- A third-party Reddit adapter remains possible today, through the documented extension point.

## Compliance

- [ ] `docs/plan/milestones.md` drops the Reddit deliverable, restates M4's exit criterion and
      records this decision
- [x] `docs/adr/README.md` registry row added

## References

- Milestone M4; #213
- [ADR-0010](0010-plugin-registry.md) — the entry point a third-party Reddit source would use
- [ADR-0015](0015-combined-sources.md) — how such a source would combine with the built-ins
- Write-ups of the November 2025 policy change, consulted 2026-11-28:
  [molehill.io](https://molehill.io/blog/reddit_killed_self-service_api_keys_your_options_for_automated_reddit_integration),
  [prowlo.com](https://prowlo.com/blog/reddit-data-api),
  [keyapi.ai](https://www.keyapi.ai/blog/reddit-data-api-overhaul-major-changes-and-migration-guide/)

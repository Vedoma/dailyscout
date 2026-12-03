---
status: 'accepted'
date: 2026-12-03
decision-makers: [akei9]
---

# ADR-0028: X as a Source — the Official Pay-per-Use API, Accounts by Id, a Monthly Budget

## Status history

- 2026-12-03 - proposed by @akei9
- 2026-12-03 - accepted by @akei9 (#329)

## Context

The accepted brief `docs/product/brief-social-sources.md` names X as the platform the
reader most wants to stop opening. Its answer to question 1 is to use the official API,
with the reader's own key and a monthly spending cap. It rejects Grok's `x_search`, which
costs the same per post plus model tokens, and returns only the posts the model chooses.

The scenarios in `docs/spec/behavior/x-source.feature` (`@AC-x-1` … `@AC-x-9`) were
written first.

What X offers, as of December 2026:

- **Pay-per-use API v2.** Credits are prepaid in the developer console. A post read costs
  about $0.005, a user read about $0.010, and there is no monthly fee. Prices are X's to
  change, so Daily Scout takes them from configuration (ADR-0026).
- **Endpoints:**
  - `GET /2/users/:id/tweets`: an account's posts, filtered by `start_time` and able to
    exclude replies and reposts;
  - `GET /2/users/by/username/:username`: the id for a handle, one user read;
  - an app-only bearer token is enough to read public posts.
- **Long posts** carry their full text in `note_tweet`, while `text` holds the first 280
  characters.

Daily Scout's sources are stateless: `SourceAdapter.fetch(config)` returns articles, and
the pipeline deduplicates them against the store after fetching (ADR-0011, ADR-0015).

## Decision Drivers

- **Every read costs money,** so the reads per run and per month must be bounded and
  reported. Reading is paid before relevance is known.
- **Stay within X's terms:** the official API and the reader's own token only.
- **Keep sources stateless,** and keep the pipeline free of adapter names (ADR-0010).

## Considered Options

- **Grok `x_search` through the xAI API.** Rejected by the owner (answer 1), for the
  reasons above.
- **Look handles up on every run.** Rejected: a user read per account per run. Thirty
  accounts read daily add about $9 a month and buy nothing.
- **Track each account's last post id in the store.** Rejected: it gives sources state.
  Filtering by `start_time` to the run's `hours_back` window costs nearly the same: with
  daily runs and a 24-hour window, each post is read about once.

## Decision

### Configuration

```json
"source": ["rss", "x"],
"x": {
  "accounts": [{"username": "acme", "id": "1234567890"}],
  "include_replies": false,
  "include_reposts": false,
  "max_posts_per_run": 100,
  "monthly_budget": 20
},
"prices": {"sources": {"x": {"post_read": 0.005, "user_read": 0.010}}}
```

- **`X_BEARER_TOKEN`** comes from the environment. A missing token fails before fetching,
  through the registry's `from_env`, naming the variable (`@AC-x-7`).
- **`accounts`** carry the id, so runs never look handles up. `dailyscout discover
  https://x.com/acme` (ADR-0027) does the one lookup, says that it was one paid user read,
  and prints the entry (`@AC-x-8`).
- **`max_posts_per_run`** defaults to 100. **`monthly_budget`** is optional, in
  `prices.currency`. A budget without a `post_read` price fails `check` (`@AC-x-6`).

### Fetching

For each account, in configuration order:
1. `GET /2/users/:id/tweets`, with `start_time` set to now minus `hours_back`.
2. Replies and reposts are excluded unless configured (`@AC-x-2`).
3. Pages of up to 100 are read until the window, the per-run bound or the budget is
   exhausted (`@AC-x-5`).

Each post becomes an article (`@AC-x-1`):

| Field | Value |
| --- | --- |
| `title` | the first line of the text, up to 120 characters |
| `link` | `https://x.com/<username>/status/<id>` |
| `description` | the first 500 characters |
| `text` | the full text, from `note_tweet` when present, capped at `article_text_max_chars` |
| `source` | `X · @<username>` |
| `published` | `created_at` |

Posts are untrusted third-party content like any article (ADR-0019).

A failed or refused request (401, 403, 429 or 5xx) ends X's part of the run. The failure is
logged in one line naming X, and the other sources' articles go on (`@AC-x-9`). The
combined source already isolates one source's failure (ADR-0015).

### Spend: counted, priced, capped

Two non-abstract additions to `SourceAdapter`, so a third-party source keeps working:
- `usage() -> dict[str, int]`: the units this run used, such as
  `{"post_read": 87, "user_read": 0}`. By default it is empty.
- `set_budget(remaining: float | None, prices: dict[str, float])`: called before `fetch`
  with what is left of the month's budget for that source. By default it does nothing.
  The combined source forwards each part to its child.

How the pieces fit:

- **The pipeline** reads `<name>.monthly_budget` and `prices.sources.<name>` for each
  configured source name. It knows the names only as configuration keys, never as
  adapters. It computes the month-to-date spend (calendar month, UTC) from the usage
  ledger, and passes what remains.
- **The X adapter** reads no more posts than the remaining budget pays for. When the
  budget is reached, it stops reading and logs that it has (`@AC-x-4`).
- **After the run,** each source's units are logged with their cost, and kept in the usage
  ledger as source entries (`@AC-x-3`). ADR-0026's ledger gains a kind, model or source,
  and a unit.
- **`dailyscout cost`** lists sources beside models.

The budget is enforced from what Daily Scout itself recorded. X's own billing is the
authority, and credits prepaid in X's console are a second, hard cap.

### Dependencies

No new package. The calls use `requests`, which is already a dependency, with the
feed timeouts and a deadline per run.

## Consequences

### Positive

- The posts of the people the reader follows, in full, through the official API, at a
  cost they set.
- No state in the source. Whether a post was already delivered or collected is decided
  by the store, as for every source.
- The spend interface serves any later paid source.

### Negative

- **Paying before relevance is known.** Every post in the window is paid for, relevant or
  not; only the bounds limit it.
- **A post read twice is paid twice** when runs are more frequent than `hours_back`.
  The documentation says to match the window to the schedule.
- **The budget is Daily Scout's own estimate,** from its ledger and the configured prices.
  Usage outside Daily Scout, or a price X changed, isn't in it.
- **Following by list or search** isn't covered; accounts only. Each can be added later
  as a new key.

### Neutral

- Each followed account is one request per run, even when it posted nothing. X charges for
  posts and users read, not for requests.

## Compliance

- [ ] api-contracts:
  - §2: `x`, `prices.sources`;
  - §3.1: `usage` and `set_budget`;
  - §3.4: the `x` source;
  - the environment table: `X_BEARER_TOKEN`.
- [ ] data-model: source entries in the usage ledger.
- [ ] technical-spec: the source section gains X; §5 adds posts as untrusted.
- [ ] Enforcement mechanism:
  - a test for each `@AC-x-` scenario, offline, against recorded API responses;
  - a test that the budget is never exceeded across a run's pages;
  - a test that no handle is looked up during a run.
- [ ] `docs/adr/README.md` registry row added

## References

- `docs/product/brief-social-sources.md`: answer 1, properties 3 and 4
- Acceptance scenarios: `docs/spec/behavior/x-source.feature`
- [ADR-0010](0010-plugin-registry.md): the registry and `from_env`
- [ADR-0015](0015-combined-sources.md): combined sources
- [ADR-0019](0019-untrusted-source-content.md): untrusted content
- ADR-0026 (proposed): the usage ledger and prices
- ADR-0027 (proposed): `dailyscout discover`
- [X API pricing](https://docs.x.com/x-api/getting-started/pricing)

---
status: 'accepted'
date: 2026-11-29
decision-makers: [akei9]
---

# ADR-0018: Semantic Versioning for the Public Surfaces from 0.5.0

## Status history

- 2026-11-29 - proposed by @akei9
- 2026-11-29 - accepted by @akei9 (#249)

## Context

`api-contracts.md` §5 says no interface is versioned or guaranteed, and leaves open whether
the CLI, the configuration schema and the adapter interfaces become semver-guaranteed, and
from which release. `CHANGELOG.md` already says the project follows Semantic Versioning, but
nothing defines what that covers. Since v0.4.0 those surfaces have changed several times,
breaking changes included: an unknown `delivery_platform` now fails, the default scoring
persona changed, and `user_context` was deprecated. Each change was recorded in the
CHANGELOG, but no rule said whether it needed a minor or a major version.

Third parties now build on these surfaces: ADR-0010 added entry points for adapters from
separate packages. They need to know what a version number promises.

## Decision Drivers

- A third-party adapter author needs to know which upgrades can break their package.
- A self-hoster upgrading needs to know when to read the CHANGELOG before running.
- The project is pre-1.0 and still changing its contracts. Freezing them now would force
  a major version every few weeks.

## Considered Options

1. *No promise until 1.0.* Honest, but it leaves third parties no guidance and makes the
   CHANGELOG's "follows Semantic Versioning" line meaningless. *Rejected.*
2. *Strict semver from 0.5.0* — every breaking change is a major version, as if already at
   1.0. Premature: three breaking changes landed in one development cycle. *Rejected.*
3. *SemVer's 0.x rule from 0.5.0, full guarantees at 1.0.* *Chosen.*

## Decision

**What is covered.** The public surfaces are the three that `api-contracts.md` defines:

| Surface | Covered |
| --- | --- |
| CLI (§1) | Command names, options and their meaning, exit codes |
| Configuration schema (§2) | Key names, types, accepted values and defaults |
| Adapter interfaces (§3) | The `SourceAdapter`, `LLMAdapter`, `DeliveryAdapter` and `ArticleStore` base classes, the registration functions and the entry-point group names |

Not covered: log text, prompt wording, the layout of delivered and reported messages
(§4 contracts stay as documented, but formatting may change), and anything not named in
`api-contracts.md`. A behaviour change on a covered surface that alters what a correct
configuration does counts as breaking, like the persona change did.

**The rule, from 0.5.0 until 1.0.** SemVer item 4 lets anything change in 0.x; this adopts
the convention Cargo and npm's caret ranges assume, where the minor version acts as the
major:

- A **patch** release (0.5.x) never breaks a covered surface.
- A **minor** release (0.6.0) may break one. Every breaking change is listed in the
  CHANGELOG as a `**BREAKING:**` entry under *Changed* or *Removed*, saying what to do.
- Where a replacement exists, the old form is **deprecated first**: it keeps working for at
  least one minor release and warns when used, as `user_context` does.

**From 1.0** a breaking change to a covered surface needs a major version. When to declare
1.0 is a separate decision.

## Consequences

### Positive

- An adapter author can pin `dailyscout>=0.5,<0.6` and know a patch upgrade is safe.
- The CHANGELOG's semver claim has a definition.

### Negative

- A breaking fix has to wait for the next minor release rather than ship in a patch.
- The version number now carries a promise, so a release needs a check that patches carry
  no `**BREAKING:**` entry.

### Neutral

- Releases before 0.5.0 are not retroactively covered.
- The store's file format is not listed here; ADR-0011 governs it.

## Compliance

- [ ] `api-contracts.md` §5 states the rule and the covered surfaces, replacing the open
      question
- [ ] `CHANGELOG.md` links its semver line to this ADR
- [ ] Enforcement mechanism: review — `.claude/commands/release.md` tells the releaser to
      refuse a patch version whose CHANGELOG section carries a `**BREAKING:**` entry
- [x] `docs/adr/README.md` registry row added

## References

- `docs/spec/api-contracts.md` §1–§5
- [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html), item 4
- [ADR-0010](0010-plugin-registry.md) — the entry points third parties build on

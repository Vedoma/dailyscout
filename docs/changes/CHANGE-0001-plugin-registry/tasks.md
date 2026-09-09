# Tasks - CHANGE-0001

The implementation tasks for this change are **TASK-001 … TASK-005**, defined in
[`docs/plan/backlog.md`](../../plan/backlog.md). They are not restated here: two copies of
the same acceptance criteria drift, and the backlog is authoritative for context, criteria
and "Do Not" constraints.

Delivery order, following the backlog's dependency graph:

1. **TASK-001** — registry with lazy registration and entry-point discovery (#62)
2. **TASK-002** — LLM adapters resolved through it (#62)
3. **TASK-003** — delivery adapters resolved through it (#63)
4. **TASK-004** — source adapter selectable, `source` config key (#64)
5. **TASK-005** — dispatch removed from `pipeline.py` (#65)

TASK-002, TASK-003 and TASK-004 are independent of one another once TASK-001 lands, so they
may proceed in any order or in parallel. TASK-005 requires all three.

Below is the work this change owns that the backlog does not: closing the delta itself.

---

### TASK-014: Fold CHANGE-0001 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0001 spec-delta, technical-spec §2.3, §2.4, §2.5, §2.6, §9.3 |
| **ADR Reference** | ADR-0010 |
| **Milestone** | 0 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-005 |
| **Status** | To Do |

**Context:** A delta is not delivered until it has folded into the living spec. Leaving it
unmerged is exactly the drift the baseline spec was written to end — the spec would once
again describe a system that no longer exists.

**Implementation Instructions:**
1. Apply every ADDED, MODIFIED and REMOVED section of the spec delta to `docs/spec/`.
2. Add the amendment row and version bump to `SPEC_VERSION.md`.
3. Move the change directory to `docs/changes/archive/`.
4. Add the changelog entry for the unknown-name behaviour change.

**Acceptance Criteria:**
- [ ] `technical-spec.md` §2.3, §2.4, §2.5 and §2.6 describe the registry, not the dispatch chains
- [ ] `api-contracts.md` §3.4 no longer states that a registry does not exist, and documents the `source` key
- [ ] The §9.3 open question about ADR-0002 is removed, since ADR-0010 supersedes it
- [ ] `SPEC_VERSION.md` carries an amendment row and a bumped version
- [ ] The change directory is under `docs/changes/archive/` and the CHANGELOG records the breaking change

**Do Not:** fold the delta before TASK-005 is merged — a spec describing a registry that is
only half wired is worse than one describing the old dispatch honestly. Do not delete the
change directory; archive it (C8).

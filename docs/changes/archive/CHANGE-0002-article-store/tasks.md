# Tasks - CHANGE-0002

The implementation tasks are **TASK-008 … TASK-013**, defined in
[`docs/plan/backlog.md`](../../plan/backlog.md) and not restated here — the backlog stays
authoritative for context, criteria and "Do Not" constraints.

Delivery order follows the backlog's dependency graph. Two prerequisites come first by rule,
not by preference:

1. **TASK-008** — acceptance scenarios, authored before any code (C10). *Delivered.*
2. **TASK-009** — the storage ADR, accepted before implementation begins (ADR-first).
   *Accepted 2026-09-16 — ADR-0011.*
3. **TASK-010** — persist each run's articles
4. **TASK-011** — deduplicate across runs
5. **TASK-012** — prune to the retention bound
6. **TASK-013** — ship a scheduled-run recipe

TASK-011, TASK-012 and TASK-013 are independent of one another once TASK-010 lands.

Below is the work this change owns that the backlog does not.

---

### TASK-015: Fold CHANGE-0002 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0002 spec-delta, technical-spec §2.3, §4; data-model §1, §5, §6 |
| **ADR Reference** | ADR-0011 |
| **Milestone** | 1 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-013 |
| **Status** | Done |

**Context:** A delta is not delivered until it folds into the living spec. CHANGE-0001
established the pattern; skipping it here would restart the drift the baseline spec was
written to end.

**Implementation Instructions:**
1. Apply every ADDED, MODIFIED and REMOVED section to `docs/spec/`.
2. Add the amendment row and version bump to `SPEC_VERSION.md`.
3. Move the change directory to `docs/changes/archive/`.
4. Add the CHANGELOG entry for the cross-run deduplication behaviour change.

**Acceptance Criteria:**
- [x] `technical-spec.md` §4 describes the store, its retention and its failure modes
- [x] `data-model.md` §5 and §6 describe retention and schema versioning instead of saying nothing is stored
- [x] `api-contracts.md` §2 documents `store_path` and `retention_days`
- [x] `SPEC_VERSION.md` carries an amendment row and a bumped version
- [x] The change directory is under `docs/changes/archive/` and the CHANGELOG records the behaviour change

**Do Not:** fold the delta before TASK-013 is merged. Do not delete the change directory;
archive it (C8).

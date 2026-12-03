# Tasks - CHANGE-0010

The implementation tasks are **TASK-054 … TASK-061**, defined in
[`docs/plan/backlog.md`](../../plan/backlog.md) and not restated here.

Order: TASK-054 (settings), TASK-056 (store) and TASK-057 (titles) first, independently →
TASK-055 (when due) → TASK-058 (pipeline), TASK-059 (`check`) and TASK-060 (`report`) →
TASK-061 (documentation).

**Folding is incremental**, as for CHANGE-0009: each code task folds its slice of the delta
with an amendment citing this change. TASK-062 is the audit, the delivery row and the
archive.

The behavioural prerequisite is delivered: `docs/spec/behavior/scheduled-delivery.feature`
(`@AC-schedule-1` … `@AC-schedule-10`) was authored before ADR-0025.

---

### TASK-062: Fold CHANGE-0010 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0010 spec-delta; technical-spec, api-contracts, data-model |
| **ADR Reference** | ADR-0025 |
| **Milestone** | 7 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-058, TASK-059, TASK-060, TASK-061 |
| **Status** | To Do |

**Acceptance Criteria:**
- [ ] The spec is audited against the running code for claims this change made false
- [ ] `SPEC_VERSION.md` carries an amendment row and the change is archived

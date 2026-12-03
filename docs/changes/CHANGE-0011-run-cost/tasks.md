# Tasks - CHANGE-0011

The implementation tasks are **TASK-063 … TASK-067**, defined in
[`docs/plan/backlog.md`](../../plan/backlog.md) and not restated here.

Order: TASK-063 (`prices`) → TASK-064 (cost lines); TASK-065 (ledger) after CHANGE-0010's
TASK-056, since it takes the next schema version → TASK-066 (`cost`) → TASK-067
(documentation).

**Folding is incremental**: each code task folds its slice of the delta with an amendment
citing this change. TASK-068 is the audit, the delivery row and the archive.

The behavioural prerequisite is delivered: `docs/spec/behavior/run-cost.feature`
(`@AC-cost-1` … `@AC-cost-6`) was authored before ADR-0026.

---

### TASK-068: Fold CHANGE-0011 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0011 spec-delta; technical-spec, api-contracts, data-model |
| **ADR Reference** | ADR-0026 |
| **Milestone** | 7 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-066, TASK-067 |
| **Status** | To Do |

**Acceptance Criteria:**
- [ ] The spec is audited against the running code for claims this change made false
- [ ] `SPEC_VERSION.md` carries an amendment row and the change is archived
- [ ] Milestone M7 is marked met, or what is missing is stated

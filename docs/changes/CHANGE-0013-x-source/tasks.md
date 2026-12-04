# Tasks - CHANGE-0013

The implementation tasks are **TASK-079 … TASK-083**, defined in
[`docs/plan/backlog.md`](../../plan/backlog.md) and not restated here.

Order: TASK-079 (settings) → TASK-080 (source spend) → TASK-081 (the X source) → TASK-082
(`discover`) → TASK-083 (documentation).

**Folding is incremental**: each code task folds its slice of the delta with an amendment
citing this change. TASK-084 is the audit, the delivery row and the archive.

The behavioural prerequisite is delivered: `docs/spec/behavior/x-source.feature`
(`@AC-x-1` … `@AC-x-9`) was authored before ADR-0028.

---

### TASK-084: Fold CHANGE-0013 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0013 spec-delta; technical-spec, api-contracts, data-model |
| **ADR Reference** | ADR-0028 |
| **Milestone** | 9 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-083 |
| **Status** | To Do |

**Acceptance Criteria:**
- [ ] The spec is audited against the running code for claims this change made false
- [ ] `SPEC_VERSION.md` carries an amendment row and the change is archived
- [ ] Milestone M9 is marked met, or what is missing is stated

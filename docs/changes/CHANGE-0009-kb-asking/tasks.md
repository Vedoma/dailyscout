# Tasks - CHANGE-0009

The implementation tasks are **TASK-045 … TASK-052**, defined in
[`docs/plan/backlog.md`](../../plan/backlog.md) and not restated here.

Order: TASK-045 (setting), TASK-046 (store), TASK-048 (answer call) and TASK-050 (extra)
first, independently → TASK-047 (selection) → TASK-049 (`kb ask`) → TASK-051 (`kb serve`)
→ TASK-052 (documentation).

**Folding is incremental**, as for CHANGE-0008: each code task folds its slice of the delta
with an amendment citing this change. TASK-053 is the audit, the delivery row and the
archive.

The behavioural prerequisite is delivered: `docs/spec/behavior/knowledge-base-asking.feature`
(`@AC-ask-1` … `@AC-ask-11`) was authored before ADR-0024.

---

### TASK-053: Fold CHANGE-0009 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0009 spec-delta; technical-spec, api-contracts |
| **ADR Reference** | ADR-0024 |
| **Milestone** | 6 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-051, TASK-052 |
| **Status** | To Do |

**Acceptance Criteria:**
- [ ] The spec is audited against the running code for claims this change made false
- [ ] `SPEC_VERSION.md` carries an amendment row and the change is archived
- [ ] Milestone M6 is marked met, or what is missing is stated

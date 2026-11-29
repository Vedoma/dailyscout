# Tasks - CHANGE-0008

The implementation tasks are **TASK-038 … TASK-043**, defined in
[`docs/plan/backlog.md`](../../plan/backlog.md) and not restated here.

Order: TASK-038 (settings) and TASK-039 (store) first, independently → TASK-040 (extraction)
and TASK-041 (rendering) → TASK-042 (the command) → TASK-043 (documentation).

**Folding is incremental**, as for CHANGE-0005 … -0007: each code task folds its slice of
the delta with an amendment citing this change. TASK-044 is the audit, the delivery row and
the archive.

The behavioural prerequisite is delivered: `docs/spec/behavior/knowledge-base.feature`
(`@AC-kb-1` … `@AC-kb-11`) was authored before ADR-0023.

---

### TASK-044: Fold CHANGE-0008 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0008 spec-delta; technical-spec, api-contracts, data-model; PRD NFR-009 |
| **ADR Reference** | ADR-0023 |
| **Milestone** | 5 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-042, TASK-043 |
| **Status** | To Do |

**Acceptance Criteria:**
- [ ] The spec is audited against the running code for claims this change made false
- [ ] PRD NFR-009 records the knowledge-base exception
- [ ] `SPEC_VERSION.md` carries an amendment row and the change is archived
- [ ] Milestone M5 is marked met, or what is missing is stated

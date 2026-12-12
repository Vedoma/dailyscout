# Tasks - CHANGE-0016

The implementation tasks are **TASK-091 … TASK-095**, defined in
[`docs/plan/backlog.md`](../../plan/backlog.md) and not restated here.

Order: TASK-091 (the catalog) → TASK-092 (settings) → TASK-093 (the source) → TASK-094
(the bound and the limits) → TASK-095 (documentation).

**Folding is incremental**: each code task folds its slice of the delta with an amendment
citing this change. TASK-096 is the audit, the delivery row and the archive.

The behavioural prerequisite is delivered: `docs/spec/behavior/research-papers.feature`
(`@AC-paper-1` … `@AC-paper-11`) was authored before ADR-0030.

---

### TASK-096: Fold CHANGE-0016 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0016 spec-delta; technical-spec, api-contracts |
| **ADR Reference** | ADR-0030 |
| **Milestone** | 11 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-095 |
| **Status** | To Do |

**Acceptance Criteria:**
- [ ] The spec is audited against the running code for claims this change made false
- [ ] `SPEC_VERSION.md` carries an amendment row and the change is archived
- [ ] Milestone M11 is marked met, or what is missing is stated

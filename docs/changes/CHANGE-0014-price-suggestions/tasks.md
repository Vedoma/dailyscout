# Tasks - CHANGE-0014

The implementation tasks are **TASK-085 … TASK-087**, defined in
[`docs/plan/backlog.md`](../../plan/backlog.md) and not restated here.

Order: TASK-085 (reading and matching) → TASK-086 (`prices suggest`) → TASK-087
(documentation).

**Folding is incremental**: each code task folds its slice of the delta with an amendment
citing this change. TASK-088 is the audit, the delivery row and the archive.

The behavioural prerequisite is delivered: `docs/spec/behavior/price-suggestions.feature`
(`@AC-prices-1` … `@AC-prices-5`) was authored before ADR-0029.

---

### TASK-088: Fold CHANGE-0014 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0014 spec-delta; technical-spec, api-contracts |
| **ADR Reference** | ADR-0029 |
| **Milestone** | 10 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-087 |
| **Status** | To Do |

**Acceptance Criteria:**
- [ ] The spec is audited against the running code for claims this change made false
- [ ] `SPEC_VERSION.md` has the delivery row, and the change is archived with its
      registry row updated
- [ ] M10 is marked met in `docs/plan/milestones.md`

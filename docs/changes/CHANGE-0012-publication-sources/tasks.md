# Tasks - CHANGE-0012

The implementation tasks are **TASK-069 … TASK-077**, defined in
[`docs/plan/backlog.md`](../../plan/backlog.md) and not restated here.

Order: TASK-069 (feed text), TASK-073 (YouTube settings), TASK-074 (`describe_video`) and
TASK-076 (`discover`) first, independently → TASK-070 (stored text) and TASK-072 (Substack
login) → TASK-071 (`--with-text`) and TASK-075 (watching videos) → TASK-077 (documentation).

**Folding is incremental**: each code task folds its slice of the delta with an amendment
citing this change. TASK-078 is the audit, the delivery row and the archive.

The behavioural prerequisite is delivered: `docs/spec/behavior/publication-sources.feature`
(`@AC-pub-1` … `@AC-pub-11`) was authored before ADR-0027.

---

### TASK-078: Fold CHANGE-0012 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0012 spec-delta; technical-spec, api-contracts, data-model |
| **ADR Reference** | ADR-0027 |
| **Milestone** | 8 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-077 |
| **Status** | To Do |

**Acceptance Criteria:**
- [ ] The spec is audited against the running code for claims this change made false
- [ ] `SPEC_VERSION.md` carries an amendment row and the change is archived
- [ ] Milestone M8 is marked met, or what is missing is stated

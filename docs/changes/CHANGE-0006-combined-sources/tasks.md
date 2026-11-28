# Tasks - CHANGE-0006

The implementation tasks are **TASK-029 … TASK-031**, defined in
[`docs/plan/backlog.md`](../../plan/backlog.md) and not restated here.

Order: TASK-029 (validation) → TASK-030 (combining) → TASK-031 (documentation).

**Folding is incremental**, as for CHANGE-0005: TASK-029 and TASK-030 each fold their slice of
the delta, with an amendment row citing this change, in the PR that ships the code. TASK-032
is the audit, the delivery row and the archive.

The behavioural prerequisite is delivered: `docs/spec/behavior/combined-sources.feature`
(`@AC-sources-1` … `@AC-sources-6`) was authored before ADR-0015.

---

### TASK-032: Fold CHANGE-0006 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0006 spec-delta, technical-spec §2.2, §2.3; api-contracts §2, §3.4 |
| **ADR Reference** | ADR-0015 |
| **Milestone** | 4 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-030, TASK-031 |
| **Status** | To Do |

**Acceptance Criteria:**
- [ ] `technical-spec.md` §2.2 and §2.3 describe the list form and `CombinedSource`
- [ ] `api-contracts.md` §2 and §3.4 document the list form and how it resolves
- [ ] The spec is audited against the running code for claims this change made false
- [ ] `SPEC_VERSION.md` carries an amendment row and the change is archived

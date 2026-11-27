# Tasks - CHANGE-0004

The implementation tasks are **TASK-020 … TASK-023**, defined in
[`docs/plan/backlog.md`](../../plan/backlog.md) and not restated here.

Order: TASK-020 (validation) → TASK-021 (`user_context` mapping) → TASK-022 (prompts).
TASK-023 (reasoning in reports) is independent of the other three.

The behavioural prerequisite is delivered: `docs/spec/behavior/reader-context.feature`
(`@AC-context-1` … `@AC-context-8`) was authored before ADR-0013.

---

### TASK-024: Fold CHANGE-0004 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0004 spec-delta, technical-spec §2.2, §2.4, §2.7; api-contracts §2 |
| **ADR Reference** | ADR-0013 |
| **Milestone** | 3 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-022, TASK-023 |
| **Status** | To Do |

**Acceptance Criteria:**
- [ ] `technical-spec.md` §2.4 describes the profile and the neutral default, and §2.2 its validation
- [ ] `api-contracts.md` §2 documents `profile` and marks `user_context` deprecated
- [ ] The spec is audited against the running code for claims this milestone made false
- [ ] `SPEC_VERSION.md` carries an amendment row and the change is archived

**Do Not:** fold before TASK-022 and TASK-023 merge; do not delete the change directory (C8).

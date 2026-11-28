# Tasks - CHANGE-0005

The implementation tasks are **TASK-025 … TASK-027**, defined in
[`docs/plan/backlog.md`](../../plan/backlog.md) and not restated here.

Order: TASK-025 (settings) → TASK-026 (adapter) → TASK-027 (documentation).

The behavioural prerequisite is delivered: `docs/spec/behavior/hackernews.feature`
(`@AC-hn-1` … `@AC-hn-6`) was authored before ADR-0014.

---

### TASK-028: Fold CHANGE-0005 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0005 spec-delta, technical-spec §2.2, §2.3; api-contracts §2 |
| **ADR Reference** | ADR-0014 |
| **Milestone** | 4 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-026, TASK-027 |
| **Status** | To Do |

**Acceptance Criteria:**
- [ ] `technical-spec.md` §2.3 describes both built-in sources, and §2.2 the two keys
- [ ] `api-contracts.md` §2 documents `hn_min_points` and `hn_max_stories`
- [ ] The spec is audited against the running code for claims this change made false
- [ ] `SPEC_VERSION.md` carries an amendment row and the change is archived

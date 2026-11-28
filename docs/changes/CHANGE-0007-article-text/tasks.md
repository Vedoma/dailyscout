# Tasks - CHANGE-0007

The implementation tasks are **TASK-033 … TASK-036**, defined in
[`docs/plan/backlog.md`](../../plan/backlog.md) and not restated here.

Order: TASK-033 (settings and extra) → TASK-034 (fetcher) → TASK-035 (pipeline and prompt)
→ TASK-036 (documentation).

**Folding is incremental**, as for CHANGE-0005 and CHANGE-0006: each code task folds its
slice of the delta with an amendment citing this change. TASK-037 is the audit, the
delivery row and the archive.

The behavioural prerequisite is delivered: `docs/spec/behavior/article-text.feature`
(`@AC-fulltext-1` … `@AC-fulltext-6`) was authored before ADR-0017.

---

### TASK-037: Fold CHANGE-0007 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0007 spec-delta, technical-spec §2.2, §2.4, §6; api-contracts §2; data-model |
| **ADR Reference** | ADR-0017 |
| **Milestone** | 4 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-035, TASK-036 |
| **Status** | To Do |

**Acceptance Criteria:**
- [ ] `technical-spec.md` §2.4 no longer records the teaser limitation as unconditional
- [ ] `api-contracts.md` §2 and `data-model.md` document the keys, the extra and `text`
- [ ] The spec is audited against the running code for claims this change made false
- [ ] `SPEC_VERSION.md` carries an amendment row and the change is archived

# Tasks - CHANGE-0017

The implementation tasks are **TASK-097 … TASK-108**, defined in
[`docs/plan/backlog.md`](../../plan/backlog.md) and not restated here.

Order: TASK-097 (the store) → TASK-098 (`kb_scope`) and TASK-099 (topics and places) →
TASK-100 (pages), TASK-101 (trends) and TASK-102 (planning) → TASK-103 (selection and
figures) → TASK-104 (sections and suggestions). TASK-105 (collections) → TASK-106 (the three
collections) runs alongside, and TASK-108 (feed dates) lets more checked feeds into them.
TASK-107 (documentation) comes last.

**Folding is incremental**: each code task folds its slice of the delta with an amendment
citing this change. TASK-109 is the audit, the delivery row and the archive.

The behavioural prerequisites are delivered: `knowledge-base-coverage.feature`
(`@AC-kbinfo-1` … `@AC-kbinfo-9`), `research-answers.feature` (`@AC-research-1` …
`@AC-research-10`) and `feed-collections.feature` (`@AC-feeds-1` … `@AC-feeds-5`) were
authored before the ADRs.

---

### TASK-109: Fold CHANGE-0017 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0017 spec-delta; technical-spec, api-contracts |
| **ADR Reference** | ADR-0031, ADR-0032, ADR-0033 |
| **Milestone** | 12 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-107 |
| **Status** | To Do |

**Acceptance Criteria:**
- [ ] The spec is audited against the running code for claims this change made false
- [ ] `SPEC_VERSION.md` carries an amendment row and the change is archived
- [ ] Milestone M12 is marked met, or what is missing is stated

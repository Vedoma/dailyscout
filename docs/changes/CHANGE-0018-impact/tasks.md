# Tasks - CHANGE-0018

The implementation tasks are **TASK-110 … TASK-126**, defined in
[`docs/plan/backlog.md`](../../plan/backlog.md) and not restated here.

Order: TASK-110 (the store) and TASK-111 (`stakes`) → TASK-112 (marking) and TASK-113
(judging) → TASK-114 (impacts in a run) → TASK-116 (impacts in the digest) → TASK-117
(alerts). TASK-115 (briefings), TASK-118 (`once-daily`) and TASK-120 (`checks()`) depend on
nothing and run alongside; TASK-119 (scored once) follows TASK-118. TASK-121 (coverage) →
TASK-122 (`dailyscout impact`) → TASK-124 (MCP). TASK-123 (knowledge base) and TASK-125
(evaluation) need only the judging. TASK-126 (documentation) comes last.

**Dependent pull requests** wait for the ones they need to merge into `develop`; the
independent ones may be open at the same time (`CLAUDE.md` §4).

**Folding is incremental**: each code task folds its slice of the delta with an amendment
citing this change. TASK-127 is the audit, the delivery row and the archive.

The behavioural prerequisites are delivered: `impact.feature` (`@AC-impact-1` …
`@AC-impact-11`), `alerts.feature` (`@AC-alert-1` … `@AC-alert-11`) and `coverage.feature`
(`@AC-coverage-1` … `@AC-coverage-10`) were authored before the code.

---

### TASK-127: Fold CHANGE-0018 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0018 spec-delta; technical-spec, api-contracts, data-model |
| **ADR Reference** | ADR-0034, ADR-0035, ADR-0036 |
| **Milestone** | 13 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-126 |
| **Status** | To Do |

**Acceptance Criteria:**
- [ ] The spec is audited against the running code for claims this change made false
- [ ] `SPEC_VERSION.md` carries an amendment row and the change is archived
- [ ] Milestone M13 is marked met, or what is missing is stated

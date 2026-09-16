# Tasks - CHANGE-0003

The implementation tasks are **TASK-016 … TASK-018**, defined in
[`docs/plan/backlog.md`](../../plan/backlog.md) and not restated here — the backlog stays
authoritative for context, criteria and "Do Not" constraints.

Order:

1. **TASK-016** — the Markdown renderer. Pure, so it can be tested hardest and first.
2. **TASK-017** — the report builder over stored history. Independent of TASK-016.
3. **TASK-018** — the `report` command, needing both.

The behavioural prerequisite is already delivered: `docs/spec/behavior/period-report.feature`
(`@AC-report-1` … `@AC-report-9`) was authored before ADR-0012, and the accepted decision
required no change to it.

Below is the work this change owns that the backlog does not.

---

### TASK-019: Fold CHANGE-0003 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0003 spec-delta, technical-spec §2.1, §2.7; api-contracts §1 |
| **ADR Reference** | ADR-0012 |
| **Milestone** | 2 |
| **Priority** | P1 |
| **Effort** | S |
| **Blocked By** | TASK-018 |
| **Status** | To Do |

**Context:** The third delta to fold. The pattern is established by TASK-014 and TASK-015;
skipping it restarts the drift the baseline spec was written to end.

**Implementation Instructions:**
1. Apply every ADDED and MODIFIED section to `docs/spec/`.
2. Add the amendment row and version bump to `SPEC_VERSION.md`.
3. Move the change directory to `docs/changes/archive/`.
4. Add the CHANGELOG entry for the new command.

**Acceptance Criteria:**
- [ ] `technical-spec.md` §2.7 describes reporting, and §2.1 lists four commands
- [ ] `api-contracts.md` §1 documents `check` and `report`, including that neither delivers
- [ ] `SPEC_VERSION.md` carries an amendment row and a bumped version
- [ ] The change directory is under `docs/changes/archive/` and the CHANGELOG records the command

**Do Not:** fold the delta before TASK-018 is merged, and do not delete the change directory;
archive it (C8). Check the folded text for claims the milestone has made false — the M1 fold
left one behind, caught only by grepping afterwards.

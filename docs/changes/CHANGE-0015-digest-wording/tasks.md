# Tasks - CHANGE-0015

Order: TASK-089 (the wording, its tests and documentation) → TASK-090 (fold and archive).

The behavioural prerequisite is part of this proposal:
`docs/spec/behavior/digest-wording.feature` (`@AC-wording-1` … `@AC-wording-3`).

---

### TASK-089: Head the digest with Daily Scout and credit it in the Slack footer

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0015 spec-delta §2.5, §2.6 |
| **ADR Reference** | N/A |
| **Milestone** | N/A |
| **Priority** | P2 |
| **Effort** | S |
| **Blocked By** | — |
| **Status** | Open |

**Acceptance Criteria:**
- [ ] Every built-in adapter's daily heading is *Daily Scout digest — <day> <Month> <year>*, the email subject included, per `@AC-wording-1`
- [ ] `period_title` gives *Daily Scout weekly digest — …* and *Daily Scout monthly digest — …* with the period spans unchanged, per `@AC-wording-2`
- [ ] The Slack footer reads *Reported by Daily Scout • N stories from M regions*, singular forms kept, per `@AC-wording-3`
- [ ] The delivery snapshots are regenerated and reviewed, and no source file or test still contains "Tech & Business Digest" or "Curated by"
- [ ] The configuration reference and the custom-adapter guide quote the new heading, and CHANGELOG has a Changed entry naming the old and new wording

**Do Not:** change the section headings or the categories, add a configuration key, or change the default `format_period_message` third-party adapters inherit.

---

### TASK-090: Fold CHANGE-0015 into the living spec and archive it

| Field | Value |
|-------|-------|
| **Spec Reference** | CHANGE-0015 spec-delta; technical-spec §2.5, §2.6 |
| **ADR Reference** | N/A |
| **Milestone** | N/A |
| **Priority** | P2 |
| **Effort** | S |
| **Blocked By** | TASK-089 |
| **Status** | Open |

**Acceptance Criteria:**
- [ ] technical-spec §2.5 and §2.6 read as the delta's *After* text, with an amendment citing CHANGE-0015
- [ ] `SPEC_VERSION.md` has the delivery row, and the change is archived with its registry row updated

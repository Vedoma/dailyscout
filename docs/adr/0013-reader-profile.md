---
status: 'accepted'
date: 2026-11-27
decision-makers: [akei9]
---

# ADR-0013: A Structured Reader Profile Replaces `user_context`

## Status history

- 2026-11-27 - proposed by @akei9
- 2026-11-27 - accepted by @akei9 (#169)

## Context

Milestone M3 makes articles judged against the reader's situation rather than general
interest (PRD US-004). Today the only lever is `user_context`: three free-text strings —
`industry`, `region`, `focus` — interpolated into the scoring prompt. It cannot say what the
reader wants to *ignore*, cannot name organisations to watch, and cannot express a role.

Worse, when it is absent the scoring prompt is not neutral. The built-in default reads:

> *"You are a news curator for a Polish/European tech ecosystem newsletter … Lower scores for:
> old news, US-only context, celebrity gossip, gaming news."*

So every reader who never configured anything is silently judged as a Polish/European
tech-newsletter audience, and a US-based user has their own market scored down. That is not
the absence of a reader model; it is a hidden, wrong one. `@AC-context-4` pins the correction.

This is a public configuration contract — users write it into files they keep and version —
which is why it is decided here rather than in a task. `milestones.md` lists it as the
decision required before M3 is decomposed.

## Decision Drivers

- Users must be able to say what matters, what does not, and who to watch.
- Existing `user_context` configurations must keep working (`@AC-context-5`).
- The unconfigured default must not assume a country, region or industry (`@AC-context-4`).
- A malformed profile must be caught before any LLM call (`@AC-context-6`).
- A change in output must be traceable to a change in the description (`@AC-context-8`).
- No new dependency, no new storage.

## Considered Options

1. **Extend `user_context` with more keys.** Least churn, but keeps a name that describes the
   mechanism ("context") rather than the thing (a reader), and keeps every field free text, so
   lists like "topics to ignore" become comma-separated strings the code has to split. *Rejected.*

2. **A single free-text `about` paragraph.** Most expressive, trivially written, and models
   read prose well. But it cannot be validated beyond "is a string", and the scenarios need
   distinct handling of *ignore* and *watch*, which prose blurs. *Rejected as the only field*
   — kept as `role`, a short free-text line inside the structure.

3. **A structured `profile` object with a small fixed set of fields.** Validatable, renders
   consistently into prompts, and each field maps to a scenario. *Chosen.*

4. **Profiles in a separate file.** Would allow several profiles per installation. Premature:
   one configuration describes one reader or one team today, and a second file is one more
   thing to keep in step. Revisit if multiple profiles per install are ever wanted.

## Decision

A new top-level configuration key, **`profile`**:

```json
"profile": {
  "role": "Head of product at a 40-person B2B fintech",
  "sector": "European fintech",
  "region": "EMEA",
  "interests": ["open banking regulation", "embedded finance", "competitor funding"],
  "ignore": ["crypto price speculation", "consumer gadget reviews"],
  "watch": ["Revolut", "Klarna", "Adyen"]
}
```

| Field | Type | Meaning |
| --- | --- | --- |
| `role` | string | Who is reading — one line, in the reader's own words |
| `sector` | string | The area being tracked |
| `region` | string | Geographic emphasis, if any |
| `interests` | list of strings | What should score higher |
| `ignore` | list of strings | What should be judged not relevant |
| `watch` | list of strings | Organisations whose appearance makes an article relevant |

Every field is optional. A profile with no non-empty field is treated as absent.

**Validation** extends the existing schema: `profile` must be an object, its string fields
strings, its list fields lists of non-empty strings, and unknown fields inside it are reported
— a misspelt `intrests` would otherwise be silently ignored, which is precisely the failure
validation exists to prevent. Errors name the field, e.g. `profile.watch`.

**Both prompts consume it.** The filtering prompt states the reader's situation and asks
for scores relative to *this reader*; `ignore` and `watch` become explicit instructions. The
summarising prompt frames "why it matters" for the stated `role`. The per-article reasoning the
filter already returns is instructed to explain relevance *to this reader*.

**The unconfigured default becomes neutral**: a professional reader with no assumed country,
region or industry. The previous Polish/European persona remains available by writing it as a
profile — `config.example.json` carries one — rather than being imposed on everyone.

**`user_context` keeps working.** It is mapped onto a profile (`industry` → `sector`,
`region` → `region`, `focus` → `interests`, split on commas) and a deprecation warning names
the replacement. If both are present, `profile` wins and the warning says `user_context` was
ignored. It is not removed in this change.

**Traceability** comes from where the profile lives: in the configuration file, which users
already keep and version. No fingerprint is written to the store — that would be the second
schema version and the first migration, for a benefit a diff of `config.json` already gives.

**Reasoning is surfaced in reports, not in digests** (PRD US-005). A report is a document read
deliberately, and the reason is already stored with each delivered article. Adding it to chat
digests would change every delivery payload and its snapshots, and lengthen a message meant to
be skimmed; that remains open as a later, opt-in change.

## Consequences

### Positive

- A reader can say what to ignore and whom to watch, which `user_context` could not express.
- Unconfigured installs stop silently favouring one country's audience.
- Malformed profiles fail in `dailyscout check`, before any paid call.
- Existing configurations keep working, with a clear path to the new form.
- Selection reasoning — produced and stored all along — finally reaches a reader.

### Negative

- **Behaviour change for unconfigured installs.** Their scoring prompt changes from the
  Polish/European persona to a neutral one, so their digests will change. Intended, recorded
  in the CHANGELOG, and reversible by writing the old persona as a profile.
- Two keys describe the reader until `user_context` is removed in a later release.
- Whether a profile makes relevance *better* is not measured. The brief's open question about
  measurement still stands, so M3's success can be demonstrated but not yet quantified.

### Neutral

- No storage change; ADR-0011's schema is untouched.
- Prompt text is an implementation detail and may be tuned without a new ADR; the `profile`
  contract above is what this decision fixes.

## Compliance

- [ ] `docs/spec/technical-spec.md` and `api-contracts.md` describe `profile`, its validation,
      the neutral default and the `user_context` mapping
- [ ] Enforcement mechanism: tests asserting each profile field reaches the filtering prompt,
      the unconfigured prompt names no country or region, a `user_context`-only config maps and
      warns, malformed profiles fail validation naming the field, and reports render reasoning
- [x] `docs/adr/README.md` registry row added
- [ ] `config.example.json` carries a `profile`
- [ ] CHANGELOG records the default-prompt change as a behaviour change

## References

- Acceptance scenarios: `docs/spec/behavior/reader-context.feature` (`@AC-context-1` …
  `@AC-context-8`), authored before this decision
- PRD US-004, US-005; milestone M3
- [ADR-0012](0012-report-rendering.md) — the renderer reasoning is surfaced through
- [ADR-0011](0011-article-store.md) — the store that already holds `reasoning`
- Constitution C12 (claims carry sources)

# Spec delta - CHANGE-0004

## ADDED - §2.4 Reader profile

Articles are judged against an optional **reader profile** (ADR-0013): `role`, `sector`,
`region`, `interests`, `ignore` and `watch`. Every non-empty field is stated in the filtering
prompt, which asks for relevance to *this reader*; `ignore` and `watch` become explicit
instructions. The summarising prompt frames "why it matters" for the stated role, and the
per-article reasoning the filter returns explains relevance to this reader.

With no profile, articles are judged for general interest to a professional reader, with **no
country, region or industry assumed**.

`user_context` remains accepted and is mapped onto a profile (`industry` → `sector`, `region`
→ `region`, `focus` → `interests` split on commas), with a deprecation warning. If both are
present, `profile` wins.

## MODIFIED - §2.4 LLM adapters

**Before:** the hard-coded default personas ("Polish/European tech ecosystem newsletter";
"senior tech journalist") are used when no `user_context` is configured.

**After:** the default persona is neutral. A specific audience is expressed as a profile.

## MODIFIED - §2.2 Configuration

**Before:** `user_context` (object) is the only way to describe the reader.

**After:** `profile` (object) describes the reader and is validated field by field; an
unknown field inside it is an error naming the field. `user_context` is deprecated.

## MODIFIED - §2.7 Reporting

**Before:** each entry carries title, source, score, region, summary and link.

**After:** each entry also shows why the article was selected, when a reason was stored.

## MODIFIED - api-contracts §2 Configuration Schema

**Before:** `user_context` is documented as the personalisation object.

**After:** adds `profile` with its six fields; marks `user_context` deprecated.

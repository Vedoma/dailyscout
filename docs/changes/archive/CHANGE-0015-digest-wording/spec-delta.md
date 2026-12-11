# Spec delta - CHANGE-0015

## MODIFIED - §2.5 Delivery adapters: the daily heading

**Before:** Each built-in adapter's `format_message` is its `format_period_message` with the
daily heading, *Daily Tech & Business Digest* and the date, so daily output is unchanged.

**After:** Each built-in adapter's `format_message` is its `format_period_message` with the
daily heading, *Daily Scout digest — 10 December 2026*: the day, unpadded, then the month
and year, as in a scheduled title (`@AC-wording-1`). (Until CHANGE-0015 it read *Daily Tech
& Business Digest — December 10, 2026*, with a hyphen instead of the dash in Slack.)

## MODIFIED - §2.5 Delivery adapters: the Slack footer

**Before:** The Slack footer credits Daily Scout (`"🤖 Curated by Daily Scout"`), not a
model: delivery adapters are not told the configured provider. (Until #202 it read "Curated
by Claude" whatever the provider.) The digest date in the Slack, Teams and email headers
uses local-time `datetime.now()` rather than UTC.

**After:** The Slack footer credits Daily Scout, not a model: delivery adapters are not told
the configured provider. It reads *Reported by Daily Scout • 2 stories from 1 region*,
counting the stories and distinct regions in the message (`@AC-wording-3`). (Until #202 it
read "Curated by Claude" whatever the provider, and until CHANGE-0015 "🤖 Curated by Daily
Scout".) The daily date in every built-in adapter's heading uses local-time
`datetime.now()` rather than UTC.

## MODIFIED - §2.6 Orchestration: `period_title`

**Before:** `period_title` names a delivery's period, for example *Weekly Tech & Business
Digest — 24 November – 1 December 2026*.

**After:** `period_title` names a delivery's schedule and period, for example *Daily Scout
weekly digest — 24 November – 1 December 2026* or *Daily Scout monthly digest — 1 December
2026 – 1 January 2027* (`@AC-wording-2`).

# Spec delta - CHANGE-0010

The decision is ADR-0025; this records where it lands in the living spec.

## MODIFIED - §2.2 Configuration; api-contracts §2

**After:** `delivery_schedule` (`daily` | `weekly` | `monthly`, default `daily`),
`delivery_weekday` (default `monday`), `delivery_day` (1–28, default 1),
`collect_max_per_run` (≥1, default 30).

## MODIFIED - §2.6 Orchestration

**After:** a daily run is unchanged. A weekly or monthly run collects up to
`collect_max_per_run` scored and summarised articles, then delivers the period's
`top_n_stories` best when a delivery is due (never delivered, or the last delivery is older
than the latest boundary at 00:00 UTC). A failed delivery records nothing; an empty period
records an empty delivery. `report` covers delivered and collected articles.

## MODIFIED - §2.3 Delivery; api-contracts §3.3

**After:** `format_period_message(articles, title)`, non-abstract.

## MODIFIED - §4; data-model; api-contracts §3.5

**After:** schema version 3: collected articles and empty deliveries; the seven
non-abstract collection methods.

## MODIFIED - §2.1 CLI; api-contracts §1

**After:** `check` shows the schedule and the next delivery; `report` counts delivered and
collected articles.

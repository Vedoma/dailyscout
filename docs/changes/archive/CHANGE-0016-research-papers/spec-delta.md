# Spec delta - CHANGE-0016

The decision is ADR-0030; this records where it lands in the living spec.

## ADDED - §2.3 Sources: the `papers` source

Disciplines from the shipped catalog; arXiv and HAL read as feeds, preprint servers
through Crossref; revised papers skipped; the window measured from the listing; bounded
per run by turns between catalogs; within each catalog's rate limit; a failing catalog
contributes nothing and the run goes on.

## MODIFIED - §2.2 Configuration; api-contracts §2

**After:** `papers` (`disciplines`, `max_per_run`, `contact_email`) and the discipline ids.

## MODIFIED - api-contracts §3.4

**After:** `papers` is a registered source.

## MODIFIED - §5, §8

**After:** abstracts are untrusted content; `contact_email` reaches Crossref only; arXiv,
HAL and Crossref are external services.

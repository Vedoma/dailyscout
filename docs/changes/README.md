# Change-based mode (post-MVP / brownfield)

The greenfield phases (1-6) bootstrap the initial living spec. **After the spec is
accepted, you never edit it ad hoc** - every change is a reviewable delta that folds back
into the living spec and is then archived. This keeps `docs/spec/**` the current truth and
keeps an agent's working context small (it reads the active tree, not the change history).

## Registry

One row per change, active or archived. The Status must match the change's `proposal.md`
(`spec-lint` checks both directions: every change has a row, every row has its directory).

| ID | Title | Status | Delivered in |
| --- | --- | --- | --- |
| [CHANGE-0001](./archive/CHANGE-0001-plugin-registry/) | Plugin registry replaces hard-coded adapter dispatch | Delivered | Spec 1.1 |
| [CHANGE-0002](./archive/CHANGE-0002-article-store/) | Persist articles across runs | Delivered | Spec 1.2 |
| [CHANGE-0003](./archive/CHANGE-0003-period-reports/) | Period reports over stored history | Delivered | Spec 1.3 |
| [CHANGE-0004](./archive/CHANGE-0004-reader-profile/) | Articles judged against a reader profile | Delivered | Spec 1.7 |
| [CHANGE-0005](./archive/CHANGE-0005-hackernews-source/) | Hacker News as a source | Delivered | Spec 1.22–1.24 |
| [CHANGE-0006](./archive/CHANGE-0006-combined-sources/) | Several sources in one run | Delivered | Spec 1.25–1.27 |
| [CHANGE-0007](./archive/CHANGE-0007-article-text/) | Summaries from the article's own text | Delivered | Spec 1.29–1.31 |
| [CHANGE-0008](./archive/CHANGE-0008-knowledge-base/) | A knowledge base built from delivered history | Delivered | Spec 1.40–1.45 |
| [CHANGE-0009](./archive/CHANGE-0009-kb-asking/) | Asking the knowledge base | Delivered | Spec 1.46–1.53 |
| [CHANGE-0010](./archive/CHANGE-0010-scheduled-delivery/) | Collect every run, deliver on a schedule | Delivered | Spec 1.54–1.61 |
| [CHANGE-0011](./archive/CHANGE-0011-run-cost/) | What Daily Scout costs | Delivered | Spec 1.62–1.66 |
| [CHANGE-0012](./archive/CHANGE-0012-publication-sources/) | Substack, YouTube and blogs | Delivered | Spec 1.67–1.75 |
| [CHANGE-0013](./archive/CHANGE-0013-x-source/) | X as a source | Delivered | Spec 1.76–1.80 |
| [CHANGE-0014](./archive/CHANGE-0014-price-suggestions/) | Suggested prices | Delivered | Spec 1.84–1.86 |
| [CHANGE-0015](./archive/CHANGE-0015-digest-wording/) | The digest names Daily Scout, not a topic | Delivered | Spec 1.96 |
| [CHANGE-0016](./archive/CHANGE-0016-research-papers/) | Research papers as a source | Delivered | Spec 1.98–1.102 |
| [CHANGE-0017](./archive/CHANGE-0017-research-assistant/) | A research assistant | Delivered | Spec 1.104–1.115 |
| [CHANGE-0018](./archive/CHANGE-0018-impact/) | Impact on what the reader has at stake | Delivered | Spec 1.118–1.122, 1.125–1.126, 1.129–1.139 |

## Lifecycle

```
/change  ->  docs/changes/CHANGE-NNNN/   (proposal + spec-delta + tasks [+ design])
             review + implement
             deliver  ->  fold the delta into docs/spec/**, bump SPEC_VERSION.md
             archive  ->  docs/changes/archive/CHANGE-NNNN/
```

- **Propose:** `/change` scaffolds `CHANGE-NNNN/` from `CHANGE-0000-template/`. The delta
  marks affected spec sections `ADDED` / `MODIFIED` / `REMOVED`.
- **Deliver:** when the change ships, apply the delta to `docs/spec/**`, add an amendment
  row to `SPEC_VERSION.md` (version bump), and move the change directory to `archive/`.
- **Archive, never delete.** Archived changes are the durable record of *why* the spec
  looks the way it does; they are out of the default agent context, not gone.

Delivered backlog tasks move to [`docs/plan/archive/`](../plan/archive/) by the same
principle - the active `docs/plan/backlog.md` holds only open work.

## Relationship to greenfield

You do not have to start greenfield. For an existing codebase, write a minimal
`docs/spec/technical-spec.md` describing what is *already* true, then drive all further
work through `docs/changes/`. This is the "brownfield first" path OpenSpec popularized,
here in plain Markdown with no CLI dependency.

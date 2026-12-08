---
status: 'accepted'
date: 2026-11-29
decision-makers: [akei9]
---

# ADR-0022: `category` Stays a String with Three Meaningful Values

## Status history

- 2026-11-29 - proposed by @akei9
- 2026-11-29 - accepted by @akei9 (#267)

## Context

`NewsArticle.category` is an `Optional[str]`. Each built-in LLM adapter's tool schema asks
the model for one of `Tech`, `Business` or `Skip`. `data-model.md` §4 has recorded an open
choice since the baseline: make `category` a real enum, or accept the string contract
explicitly.

What happens to the value today:

- **Filtering.** `Skip` excludes the article (technical-spec §2.4). Since ADR-0019, an answer
  whose category is not text is ignored, but any string is accepted.
- **Rendering.** Every delivery adapter and the period report give `Tech` and `Business`
  their own sections. Anything else, including `None`, renders under *Other* (#196), so no
  article is lost.
- **Storage.** The store keeps the value as given, as text (ADR-0011).
- **Third-party adapters** set the field themselves and are free to use other labels.

## Decision Drivers

- A third-party adapter or a model that returns an unexpected label must not lose the
  article (#196).
- `NewsArticle` is what third-party adapters build and return. A type change there is a
  breaking change under ADR-0018.
- Stored history should record what the model said, not a normalised guess.

## Considered Options

1. *A `str`-valued `Enum` in code.* `category` would be typed `Category | None`, and an
   unknown value would be rejected or mapped when the answer is applied.
   - It breaks third-party adapters that set a plain string.
   - It forces a choice for unknown values: rejecting loses the article, and mapping loses
     the label.
   - It adds no behaviour beyond what *Other* already gives.
   *Rejected.*
2. *Normalise unknown values to `None` when the answer is applied.* Safe to render, but the
   stored history and the report lose the model's label, and *Other* already renders them
   safely. *Rejected.*
3. *Accept the string contract explicitly.* *Chosen.*

## Decision

`category` is `Optional[str]`, by design.

- Three values carry meaning:
  - `Skip` excludes the article from the digest.
  - `Tech` and `Business` get their own sections.
- Any other string, or `None`, is a valid value. It is stored as given and rendered under
  *Other*.
- The built-in adapters keep asking for the three values in their tool schemas. The schema
  steers the model; the code does not enforce it.
- The only runtime check is ADR-0019's: a model answer whose category is not a string is
  ignored.
- A new meaningful value, such as a third section, needs an ADR. It changes rendering on
  every platform, and a value a model already returns would start to mean something.

## Consequences

### Positive

- No change for third-party adapters or stored history. The current behaviour becomes the
  documented contract.
- The data model's last ADR candidate is settled.

### Negative

- A typo-level label from the model, such as `tech`, renders under *Other* rather than
  *Tech*. This is accepted: it is visible, and nothing is lost.

### Neutral

- Matching is case-sensitive, as it is today.

## Compliance

- [ ] `data-model.md` §4 states the contract and drops the ADR candidate marker, and its
      enforcement wording reflects ADR-0019's validation
- [ ] Enforcement mechanism: the existing tests that pin *Other* rendering (#196) and
      ADR-0019's validation tests. No new mechanism
- [x] `docs/adr/README.md` registry row added

## References

- `docs/spec/data-model.md` §4
- [ADR-0019](0019-untrusted-source-content.md): answer validation
- [ADR-0018](0018-semver-public-surfaces.md): what counts as breaking
- #196: unknown categories render under *Other*; #266

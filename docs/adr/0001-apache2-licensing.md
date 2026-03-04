# ADR-0001: Apache 2.0 Licensing with Separate Premium Repository

## Status

accepted

## Context

Daily Scout is being open-sourced to build community adoption and thought leadership. We need to choose a license that:

1. Maximizes enterprise adoption (no legal friction)
2. Allows future monetization through premium features
3. Encourages community contributions
4. Protects against competitors offering it as a managed service (nice to have, not critical)

We evaluated several options:
- **MIT**: Maximum permissiveness, no patent protection
- **Apache 2.0**: Permissive + patent grant, enterprise standard
- **AGPL-3.0**: Strong copyleft, many enterprises prohibit
- **BSL**: Not OSI-approved, community pushback

## Decision

We will use **Apache 2.0** for the open-source repository (`vedoma/dailyscout`).

Future premium features will live in a **separate private repository** (`vedoma/dailyscout-premium`) with a proprietary license. The premium repository will depend on the open-source package as a dependency.

### Repository Structure

```
PUBLIC: github.com/vedoma/dailyscout (Apache 2.0)
├── Core pipeline
├── LLM adapters
├── Delivery adapters
├── Source adapters
└── Plugin system

PRIVATE: github.com/vedoma/dailyscout-premium (proprietary)
├── Web portal
├── Subscription system
├── Premium plugins
└── Depends on: dailyscout>=1.0.0
```

### Why Not Dual License?

Dual licensing (e.g., AGPL + Commercial) adds complexity:
- Requires CLA for all contributions
- Confuses potential contributors
- Creates perception of "open core bait-and-switch"

Since our primary goal is adoption and thought leadership (not revenue), simplicity wins.

### Why Not Monorepo?

A single monorepo with selective publishing would require:
- Complex CI/CD for selective mirroring
- Risk of accidentally leaking proprietary code
- Additional tooling overhead

Two repositories is simpler and safer for a small team.

## Consequences

### Positive

- **Enterprise adoption**: Apache 2.0 is universally accepted
- **Patent protection**: Explicit patent grant protects contributors and users
- **Simple contribution**: No CLA required, low friction
- **Clean separation**: No risk of proprietary code leaks
- **Plugin architecture**: Forces good extensibility design

### Negative

- **No copyleft protection**: Competitors can fork without contributing back
- **Two repos to maintain**: Slightly more overhead than monorepo
- **Premium depends on public**: Breaking changes in core affect premium

### Neutral

- Apache 2.0 requires preserving copyright notices in derivatives
- Premium features must be designed as plugins from the start

## References

- [Apache 2.0 License](https://www.apache.org/licenses/LICENSE-2.0)
- [Choose a License](https://choosealicense.com/licenses/apache-2.0/)
- [Open Core Model](https://en.wikipedia.org/wiki/Open-core_model)

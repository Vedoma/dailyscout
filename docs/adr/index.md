# Architecture Decision Records

This project uses [MADR](https://adr.github.io/madr/) (Markdown Any Decision Records) to
document significant architectural decisions.

| ADR | Title | Status |
|-----|-------|--------|
| [0001](0001-apache2-licensing.md) | Apache 2.0 Licensing with Separate Premium Repository | accepted |
| [0002](0002-plugin-architecture.md) | Plugin Architecture for Extensibility | superseded by ADR-0010 |
| [0003](0003-llm-adapter-pattern.md) | LLM Adapter Pattern and Provider Selection | accepted |
| [0004](0004-delivery-adapter-pattern.md) | Delivery Adapter Pattern and Platform Selection | accepted |
| [0005](0005-click-cli-entry-point.md) | Click CLI Entry Point and JSON Config Format | accepted |
| [0006](0006-per-task-model-routing.md) | Per-task Model Routing | accepted |
| [0007](0007-documentation-tooling.md) | MkDocs Material as Documentation Tooling | accepted |
| [0008](0008-pypi-publishing-strategy.md) | PyPI Publishing via OIDC Trusted Publishers | accepted |
| [0009](0009-container-strategy.md) | Dual-Registry Container Strategy with Multi-Arch Builds | accepted |
| [0010](0010-plugin-registry.md) | Lazy Plugin Registry with Entry-Point Discovery | accepted |
| [0011](0011-article-store.md) | SQLite Article Store Behind a Swappable Interface | accepted |
| [0012](0012-report-rendering.md) | Reports Render to Markdown and Reuse Delivery Transport | accepted |
| [0013](0013-reader-profile.md) | A Structured Reader Profile Replaces `user_context` | accepted |

## Lifecycle

```
proposed → accepted → [deprecated | superseded]
         ↘ rejected
```

ADRs are **immutable once accepted** — to supersede a past decision, create a new ADR and
mark the old one as `superseded by ADR-XXXX`.

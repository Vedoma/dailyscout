# Architecture Decision Records

This directory contains Architecture Decision Records (ADRs) for Daily Scout.

We use [MADR](https://adr.github.io/madr/) (Markdown Any Decision Records) format.

## Index

| ADR | Title | Status |
|-----|-------|--------|
| [0000](0000-template.md) | Template | - |
| [0001](0001-apache2-licensing.md) | Apache 2.0 Licensing with Separate Premium Repository | accepted |
| [0002](0002-plugin-architecture.md) | Plugin Architecture for Extensibility | accepted |
| [0003](0003-llm-adapter-pattern.md) | LLM Adapter Pattern and Provider Selection | accepted |
| [0004](0004-delivery-adapter-pattern.md) | Delivery Adapter Pattern and Platform Selection | accepted |
| [0005](0005-click-cli-entry-point.md) | Click CLI as the Package Entry Point and JSON as the Config Format | accepted |
| [0006](0006-per-task-model-routing.md) | Per-task Model Routing via model_filter and model_summarize | accepted |
| [0007](0007-documentation-tooling.md) | MkDocs Material as Documentation Tooling | accepted |
| [0008](0008-pypi-publishing-strategy.md) | PyPI Publishing via OIDC Trusted Publishers | accepted |
| [0009](0009-container-strategy.md) | Dual-Registry Container Strategy with Multi-Arch Builds | accepted |

## Creating a New ADR

1. Copy `0000-template.md` to `NNNN-title.md`
2. Fill in the template
3. Set status to `proposed`
4. Submit PR for discussion
5. Update status after decision

## Lifecycle

```
proposed → accepted → [deprecated | superseded]
         ↘ rejected
```

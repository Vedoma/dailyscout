# Architecture Decision Records

This directory contains Architecture Decision Records (ADRs) for Daily Scout.

We use [MADR](https://adr.github.io/madr/) (Markdown Any Decision Records) format.

## Index

| ADR | Title | Status |
|-----|-------|--------|
| [0000](0000-template.md) | Template | - |
| [0001](0001-apache2-licensing.md) | Apache 2.0 Licensing with Separate Premium Repository | accepted |
| [0002](0002-plugin-architecture.md) | Plugin Architecture for Extensibility | accepted |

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

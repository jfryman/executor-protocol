# Decisions

## 2026-12-19: Publish the wire format as a standalone v0 draft

The request, decision, and audit formats live in a public, language-neutral repository so different agent implementations can review and discuss the same contract. The decision-core formal model and any executor implementation remain in their owning repositories.

The initial document is `SPEC.md`, protocol version 0.1. Publishing is not a declaration of stability, interoperability, or production readiness; the document's open points remain unresolved.

## 2026-12-19: Keep examples environment-neutral

Examples use generic identities, commands, targets, and placeholders. Private environment names, network addresses, credential locations, and service URLs do not belong in the public protocol or its project history.

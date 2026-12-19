---
owns: executor-protocol, executor wire format, request decision audit, agent execution protocol
not-owns: decision core proofs -> their formal model repositories; executor implementations -> their implementation repositories
---

# Executor Protocol summary

Executor Protocol is a public, language-neutral v0 draft describing JSON Lines requests, decisions, and append-only audit records for a client, a decision core, and an executor. `SPEC.md` is the canonical document and currently specifies protocol version 0.1; no implementation or production deployment is part of this repository. The initial draft was published on 2026-12-19 with generic examples, explicit proof boundaries, and unresolved questions about signatures, command templates, replay handling, and approval scope.

## Current state

- Draft protocol: request, stop, decision, and audit message formats.
- Trace correlation: W3C trace and span identifiers.
- Decision behavior: ordered allow, deny, and defer rules, including terminal stop behavior.
- Audit behavior: records for every request, stable-storage writes around execution, and hash chaining.
- No implementation, release, signature scheme, or interoperability test suite exists yet.

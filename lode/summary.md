---
owns: executor-protocol, executor wire format, request decision audit, agent execution protocol
not-owns: decision core proofs -> their formal model repositories; executor implementations -> their implementation repositories
---

# Executor Protocol summary

Executor Protocol is a public, language-neutral v0 draft describing JSON Lines requests, decisions, and append-only audit records for a client, a decision core, and an executor. `SPEC.md` is the canonical document and specifies protocol version 0.2 (draft); no implementation or production deployment is part of this repository.

## Current state

- Messages: request, stop, decision, and an audit record per phase, each with a JSON Schema.
- Approvals: one operation, used once, by the agent it was granted to; given by the target's owner, a person who showed presence. For a group, any one member. Policy approvers and multi-step plans are reserved, not designed.
- One-way doors: a class policy does not declare reversible always needs a fresh approval from a person.
- Agents: directed (for a person) or autonomous (as itself), each with a person answerable for it. An autonomous agent's lane is only what it owns itself. An agent is never an approver.
- Audit: phases intent, issued, started, finished; a crash after the start is `unknown` until a reconciled record; hash chain over the lines as written.
- Trace correlation: W3C trace and span identifiers.
- Checked in CI: schemas, cross-record rules, and the chain, on valid and invalid examples.
- The proved theorems are about the 0.1 decision rules. Nothing 0.2 or 0.3 adds is proved.
- No release, signature scheme, or interoperability test suite exists yet. Open questions are in one list at the end of `SPEC.md`.

# Decisions

## 2026-12-19: Publish the wire format as a standalone v0 draft

The request, decision, and audit formats live in a public, language-neutral repository so different agent implementations can review and discuss the same contract. The decision-core formal model and any executor implementation remain in their owning repositories.

The initial document is `SPEC.md`, protocol version 0.1. Publishing is not a declaration of stability, interoperability, or production readiness; the document's open points remain unresolved.

## 2026-12-19: Keep examples environment-neutral

Examples use generic identities, commands, targets, and placeholders. Private environment names, network addresses, credential locations, and service URLs do not belong in the public protocol or its project history.

## 2026-12-22: What 0.2 takes from issues #1 to #4

Decided in the issues: an approval covers one operation; one-way doors always need a fresh approval from a person, and undeclared means one-way; agents are directed or autonomous and never approve; the executor is required at ownership boundaries and one-way doors and is opt-in elsewhere.

Chosen while drafting, open to review:

- The chain hashes the line as written, so verifying it needs no canonical JSON. Only the command digest needs that.
- A denied or deferred request gets one `finished` record. Then "last phase is not complete" always means "recover this".
- A crash after `started` is recorded as `unknown`. Only a check of the target resolves it, in a separate `reconciled` record. Nothing is relaunched.
- The approval is used up when `intent` is flushed, not when the command runs. A crash can waste an approval, but it can never be used twice.
- Left out because nothing goes wrong without them yet: `max_uses` (an old core that ignored it would allow one use, the safe side), an alias for `credential_id`, the target's owner in the decision (`policy_version` pins it).

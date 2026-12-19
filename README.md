# Executor Protocol

A shared, language-neutral specification for requests, decisions, and audit records between an agent client, a decision core, and a privileged executor.

**This is a v0 draft.** `SPEC.md` specifies version `0.1`; it is not a stability promise or a claim that an implementation exists. Before version 1.0, any part of the protocol may change.

The draft defines JSON Lines messages with version negotiation, W3C trace identifiers, short-lived tickets and approvals, ordered decision rules, and chained audit records. It also states which properties have been proved of a decision-core specification and which remain unproved.

Read [the specification](SPEC.md) for the complete message formats, examples, and open questions. The [project lode](lode/lode-map.md) records the document's current state and maintenance practices.

## Change process

Open an issue or pull request to discuss a revision. Keep generic examples free of environment-specific names, addresses, credentials, and URLs. Validate Markdown locally before submitting a change.

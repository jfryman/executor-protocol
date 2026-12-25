# Executor Protocol

A shared, language-neutral specification for requests, decisions, and audit records between an agent client, a decision core, and a privileged executor.

**This is a v0 draft.** `SPEC.md` specifies version `0.3`; it is not a stability promise or a claim that an implementation exists. Before version 1.0, any part of the protocol may change.

The draft defines JSON Lines messages with version negotiation, W3C trace identifiers, short-lived tickets for directed and autonomous agents, single-use approvals by a person, one-way doors, ordered decision rules, and a chained audit record for each phase of a command. It also states which properties have been proved of a decision-core specification and which remain unproved.

Read [the specification](SPEC.md) for the message formats and open questions, and [the changelog](CHANGELOG.md) for what changed since 0.1. [`schema/`](schema/) has a JSON Schema for each message, and [`examples/`](examples/README.md) has complete stories, valid and invalid, that CI checks. The [project lode](lode/lode-map.md) records the document's current state and maintenance practices.

## Change process

Open an issue or pull request to discuss a revision. Keep generic examples free of environment-specific names, addresses, credentials, and URLs. Every new field needs one sentence on what goes wrong without it. Run the checks in [`examples/README.md`](examples/README.md) and validate Markdown before submitting a change.

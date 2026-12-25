# Lode map

## Project state

- [Summary](summary.md) - Purpose, ownership, and current draft state.
- [Terminology](terminology.md) - Roles, messages, credentials, and protocol vocabulary.
- [Practices](practices.md) - Scope, revision process, and local validation.
- [Decisions](decisions.md) - Durable design and publication decisions.

## Plans

- [Roadmap and open work](plans/README.md) - Questions to resolve before a stable protocol or conformance tooling.

## Canonical document

- [`SPEC.md`](../SPEC.md) - Executor protocol version 0.3 draft: messages, signed tickets, rule book, rules, audit phases, open points.
- [`CHANGELOG.md`](../CHANGELOG.md) - What changed between draft versions.
- [`schema/`](../schema/) - JSON Schema per message: what a writer of this version may write.
- [`vectors/`](../vectors/signed-request.json) - One request with real signatures; `tools/check_vector.py` checks it.
- [`examples/`](../examples/README.md) - Valid and invalid stories, with the expected result of each.
- [`tools/`](../tools/) - `verify_chain.py` (chain only), `check_examples.py` (schemas and cross-record rules), `make_examples.py` (writes the examples).
- [`README.md`](../README.md) - Public introduction and draft-status notice.

## Scratch

- `tmp/` - Git-ignored working notes; never commit scratch material.

# Practices

## Scope

This repository contains protocol documentation and its project knowledge. It does not contain an executor, a decision core, deployment configuration, or production credentials.

## Changing the draft

- Treat `SPEC.md` as the canonical document. Discuss substantive changes in an issue or pull request before treating them as accepted protocol.
- Preserve the `MAJOR.MINOR` compatibility rules. Increment the draft version for a protocol change and explain its compatibility impact.
- Update every affected message schema, example, rule-order description, and audit requirement together.
- Distinguish statements proved of a formal model from properties demonstrated of an implementation.
- Use only generic identities, targets, hosts, addresses, credentials, and URLs in examples. Never include real secrets or environment-specific details.
- Keep JSON examples on one line per message and consistent with the 4096-byte message limit described by the draft.

## Validation

- Run Markdown lint locally before committing. With Node.js available, use `npx --yes markdownlint-cli2 '**/*.md'`.
- The initial `SPEC.md` is preserved byte-for-byte from the reviewed draft. `.markdownlint.json` relaxes only spacing, line-length, and table-style rules; retain substantive checks such as fenced-code language labels.
- Scan the complete repository for private identifiers and accidental secrets before publishing or submitting a change.
- Compare the specification against the prior version when compatibility is intended; there is no automated conformance suite yet.

## Decisions and plans

Record durable design choices in `lode/decisions.md` and link the motivating issue or pull request. Keep unresolved protocol questions visible in `SPEC.md` and `lode/plans/README.md`. Do not represent a draft design choice as consensus without review.

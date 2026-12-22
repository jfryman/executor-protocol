# Practices

## Scope

This repository contains protocol documentation, its schemas and examples, the scripts that check them, and its project knowledge. It does not contain an executor, a decision core, deployment configuration, or production credentials.

## Changing the draft

- Treat `SPEC.md` as the canonical document. Discuss substantive changes in an issue or pull request before treating them as accepted protocol.
- Preserve the `MAJOR.MINOR` compatibility rules. Increment the draft version for a protocol change and explain its compatibility impact.
- Every new field needs one sentence on what goes wrong without it (the "Without it" column in `SPEC.md`). A field that cannot pass stays out.
- Update every affected message schema, example, rule-order description, and audit requirement together.
- Distinguish statements proved of a formal model from properties demonstrated of an implementation.
- Use only generic identities, targets, hosts, addresses, credentials, and URLs in examples. Never include real secrets or environment-specific details.
- Change examples in `tools/make_examples.py` and run it; never edit the `.jsonl` files by hand. A new rule gets an invalid example and its exact error in `examples/expected.json`.

## Validation

- Run Markdown lint locally before committing. With Node.js available, use `npx --yes markdownlint-cli2 '**/*.md'`.
- Run `python3 tools/check_examples.py` (needs `jsonschema`) and `python3 tools/verify_chain.py examples/valid/*.jsonl`. CI (`.github/workflows/check.yml`) runs both, plus Markdown lint and a check that the committed examples are the generated ones.
- `.markdownlint.json` relaxes only spacing, line-length, and table-style rules; retain substantive checks such as fenced-code language labels.
- Scan the complete repository for private identifiers and accidental secrets before publishing or submitting a change.
- Compare the specification against the prior version when compatibility is intended. The checker reads messages after the fact; it is not a conformance suite for an implementation.

## Decisions and plans

Record durable design choices in `lode/decisions.md` and link the motivating issue or pull request. Keep unresolved protocol questions visible in `SPEC.md` and `lode/plans/README.md`. Do not represent a draft design choice as consensus without review.

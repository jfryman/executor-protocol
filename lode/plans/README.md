# Plans

The repository currently publishes a draft, not an implementation roadmap. Resolve these protocol questions through public review before declaring version 1.0 stable:

- Select issuer signature algorithms and define key distribution and rotation.
- Decide whether command argument vectors are free-form or generated from typed, class-specific templates.
- Define request identifier retention and replay windows.
- Decide whether an approval can authorize only one command digest or a constrained class of commands.
- Add shared JSON test vectors covering valid, malformed, stopped, expired, replayed, and unsupported-version requests.
- Define canonical JSON serialization and digest inputs precisely enough for independent implementations to reproduce them.
- Define audit-record storage, hash-chain verification, and behavior when the pre-execution durable write fails.

No implementation, conformance suite, release, or deployment is currently scheduled by this repository.

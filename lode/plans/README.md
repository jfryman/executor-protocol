# Plans

The repository currently publishes a draft, not an implementation roadmap. Resolve these protocol questions through public review before declaring version 1.0 stable:

- The open points at the end of `SPEC.md`. That is the only list of them.
- Test the crash-recovery path against common brokers: readable lease ids in their logs, and lookup by `request_id`.
- Extend the formal model to the 0.2 rules: one-way doors, single use, freshness, agent kinds, owners and groups.
- Add test vectors for a decision core: malformed, stopped, expired, repeated, and unsupported-version requests.

No implementation, conformance suite, release, or deployment is currently scheduled by this repository.

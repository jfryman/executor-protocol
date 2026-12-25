# Changelog

## 0.3 (draft, 2026-12-24)

Only adds. An 0.3 core reads 0.2 messages.

### New
- **Signed ticket**: `ticket` is a compact JWS (`EdDSA`) with `aud`, `iss`, `iat`, `exp` and the hash of the session's key. `proof`: the session signs the request (`ES256`). A copied ticket is worth nothing to anyone else.
- **Rule book**: a person signs rules beforehand, all in one versioned text. A request names the book and the rule in place of an approval. Never for `one_way`.
- Taking a book back leaves a value that nobody could know before, and every later book has to name it: a signature given earlier can't put a book in force again.
- Decision: `score`, `would_allow`.
- `schema/ticket.schema.json`, 19 examples, and `vectors/signed-request.json`: one request with real signatures.
- An executor that takes signed tickets no longer takes a request with the object form, also not one that calls itself 0.2.

### Decided
- A target that an agent owns: the person answerable for the agent approves (open point 2 of 0.2).
- Reserved since 0.2 and still so: an approver of kind `policy`. A rule is a person's word given beforehand, not a policy that approves.

## 0.2 (draft, 2026-12-22)

0.2 breaks 0.1, which is allowed before 1.0. A 0.1 program cannot read 0.2 approvals or audit records.

### Changed
- **Audit record**: one record per phase (`intent`, `issued`, `started`, `finished`) instead of one record written twice.
  The request and decision are in the first record only. A `reconciled` record follows a crash whose outcome was `unknown`,
  once the target has been checked.
- **Credential**: `credential` (broker, role, lease id or the reason there is none, subject) replaces
  `execution.credential_id`.
- **Approval**: `covers` was a digest and is now an object with a kind; `approver` was a string and is now an object with a kind.
- **Command digest** also covers `preconditions`, and its canonical form is defined (`canon` `v1`). 0.1 did not define one.
- **Chain**: `previous` is the hash of the line before it, as written.
- **Rules**: a `one_way` class needs an approval even if it is plain (rule 4). A wrong `command.digest` is deferred (rule 2). An
  agent's ticket that does not say what kind of agent it is, or for whom, is denied (rule 3).
- **`on_behalf_of`** is required in an agent's ticket and is always a person, or `null` when nobody asked an autonomous agent.
- **Size limit**: 4096 bytes is for requests and decisions. An audit record holds both, so it could not keep to it.

### Added
- Ticket: `subject_kind`, `owner`, `groups` (optional).
- Command: `preconditions`, `canon`.
- Approval: `approval_id`, `granted_to`, `approver.member_of`, `presence`, `approved_at`, `basis` (optional). Single use. An approver of kind `policy` is reserved.
- Decision: `approval_ids`, `approval_from`, `authority`, `executor_reasons`, `policy_version`.
- Audit record: `phase`, `recorded_at`, `observed`, `not_run_reason`, `recovery`, `outcome`.
- Request: `plan_id` and `step` are reserved.
- Policy: `reversible` or `one_way` per class, and an owner per target: a person, a group or an agent. The owner approves;
  for a group, any one member. When the executor is required.
- One rule for unknown kinds: whoever writes or decides refuses, whoever reads keeps and flags.
- JSON Schemas, example files, and scripts that check them.

### Removed
- `record_digest`. A record cannot hold the hash of its own line, and `previous` in the next record does the job.
- `execution.credential_id`. An alias would help no one: a 0.1 reader cannot read these records anyway.
- "Destructive or not" for a class. No rule used it; `one_way` says what matters.

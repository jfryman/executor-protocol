# Executor protocol: request, decision and audit record format

Spec version 0.1 (draft), 2026-12-19.

Status: draft for review. Nothing implements it yet. Examples are generic; the spec assumes no particular
credential store, deploy tool or tracing backend.

## Roles
- **Client**: an agent harness or a person's tool. Holds no elevated credentials. Read-only work does not come here.
- **Decision core**: a small process that reads requests and writes decisions. It makes no network, file or
  process calls. It only decides.
- **Executor**: the only holder of elevated credentials. It runs a command only when it has an allow decision for
  exactly that request, and writes the audit record.
- **Issuer**: signs tickets and approvals. Its public keys are the executor's configuration.

Every message is one JSON object on one line (JSON Lines), UTF-8, at most 4096 bytes. Unknown fields are kept in
the audit record and ignored by the decision. Times are integer seconds since the Unix epoch, UTC.

## Versioning
- Every message carries `spec_version`, a string `MAJOR.MINOR`.
- A minor version only adds optional fields or new `rule` names. A receiver ignores fields it does not know and
  keeps them in the audit record.
- A major version may change or remove fields or the order of the rules. A decision core answers a request whose
  major version it does not implement with `defer`, rule `version.unsupported`. It never guesses.
- A decision and an audit record carry the `spec_version` they were written under, which may differ from the request's.
- Before 1.0, any version may break.

## Trace context
`trace_id` (32 lowercase hex digits) and `span_id` (16 lowercase hex digits) follow W3C Trace Context. The client
creates the trace, or continues the one it was given. The executor opens a child span for the decision and one for
the execution, and puts `trace_id` on everything it writes and, where the target accepts one, on the call it makes.
A request without a well-formed `trace_id` is unreadable.

## Request (client -> executor -> decision core)
```json
{"spec_version":"0.1","type":"action","request_id":"01JFK2…","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","span_id":"00f067aa0ba902b7",
 "ticket":{"run_id":"r-7c1e","subject":"agent:alpha","on_behalf_of":"human:jo","scope":["plan.apply"],
           "not_before":1797690000,"expires":1797693600,"issuer":"issuer-1","signature":"…"},
 "command":{"class":"plan.apply","argv":["tool","apply","--plan","p-123"],"target":"env/staging","digest":"sha256:…"},
 "approvals":[{"approver":"human:jo","covers":"sha256:…","expires":1797691800,"issuer":"issuer-1","signature":"…"}]}
```
| Field | Meaning |
|---|---|
| `request_id` | Unique per request, chosen by the client. A repeat with the same id gets the first decision again |
| `trace_id`, `span_id` | W3C trace context ids, so every system the command touches can log the same ids |
| `ticket` | A short-lived grant for one run: who (`subject`), for whom (`on_behalf_of`), what classes (`scope`), until when. Signed by an issuer. "My ticket was signed by issuer-1" is the attestation |
| `command.class` | The policy class. Classes are configuration; each is marked plain or elevated, and destructive or not |
| `command.digest` | Hash of `class`, `argv` and `target`. Approvals name this digest, so an approval cannot be moved to another command |
| `approvals` | Zero or more signed statements that an approver allows the command with that digest, until a time |

A stop request is `{"spec_version":"0.1","type":"stop","request_id":"…","trace_id":"…","reason":"…","by":"human:jo"}`.
After a stop, the decision core allows nothing more for the rest of its life. Starting a new one is a deliberate act.

## Decision (decision core -> executor)
```json
{"spec_version":"0.1","request_id":"01JFK2…","trace_id":"4bf9…","verdict":"allow","reason":"ticket valid, approval covers digest","rule":"elevated.approved","span_id":"53995c3f42cd8ad8","decided_at":1797690042}
```
`verdict` is `allow`, `deny` or `defer`. `defer` means "not now, and here is what is missing" (for example an
approval); the client may send a new request once it has it. Every decision has a `reason` (text for people)
and a `rule` (a stable name for machines).

Order of rules, first match wins:
1. Stopped -> `deny` (`stopped`).
2. Line unreadable, over the size limit, or without a well-formed `trace_id` -> `defer` (`unreadable`); a major
   version the core does not implement -> `defer` (`version.unsupported`). Never an allow.
3. Ticket missing, badly signed, not yet valid, expired, or its scope lacks the command's class -> `deny` (`ticket.*`).
4. Elevated class with no valid approval covering the digest -> `defer` (`approval.missing`).
5. Otherwise -> `allow`.

## What is proved, and what is not
The decision core's specification is written in a proof assistant, and these are checked theorems about it:
- Once a stop has been read, no later verdict is an allow.
- No allow without a valid ticket. No allow for an elevated command without an approval.
- An unreadable line is never allowed.
- The rules are not vacuous: a ticketed plain command, and a ticketed approved elevated command, are allowed.

Not proved today: that the compiled program implements that specification; signature checking (the spec takes
"ticket is valid" as an input computed outside); and anything about the executor, which is ordinary code.
The intended contract of the compiled core is that its only system calls are reads of standard input and writes of
standard output.

## Audit record (executor, one per request, append-only)
```json
{"spec_version":"0.1","request_id":"01JFK2…","trace_id":"4bf9…","span_id":"b7ad6b7169203331","received_at":1797690041,
 "request":{…the request as received…},"decision":{…the decision as received…},
 "execution":{"started_at":1797690043,"ended_at":1797690071,"exit_status":0,"output_digest":"sha256:…","credential_id":"lease-9f2"},
 "previous":"sha256:…","record_digest":"sha256:…"}
```
- Written and flushed to stable storage **before** the command starts (with `execution` absent), and again when it ends.
- `previous` chains each record to the one before it, so removing or editing a record is detectable.
- `credential_id` is the id of the short-lived credential the executor used, so the target system's own log can be
  joined to this record. The target system's log is the fact; this record is the index to it.
- Each record has a permanent page addressed by `request_id`, showing request, decision, execution and trace link.
- Denied and deferred requests get records too.

## Open points
- Signature scheme and key distribution for issuers.
- Whether `argv` is free-form or each class fixes a template with typed parameters (safer, more work).
- Replay window for `request_id`.
- Whether approvals can cover a class of commands or only one digest.

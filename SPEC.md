# Executor protocol: request, decision and audit record format

Spec version 0.2 (draft), 2026-12-22. Changes from 0.1 are in [CHANGELOG.md](CHANGELOG.md).

Status: draft for review. No published implementation follows it yet. Examples are generic; the spec assumes no
particular credential store, deploy tool or tracing backend. Complete messages are in [`examples/`](examples/README.md),
and there is a JSON Schema for each message in [`schema/`](schema/). Snippets below are shortened with `…`.

## Roles
- **Client**: an agent harness or a person's tool. Holds no elevated credentials. Read-only work does not come here.
- **Decision core**: a small process that reads requests and writes decisions. It makes no network, file or
  process calls. It only decides.
- **Executor**: the only holder of elevated credentials. It runs a command only when it has an allow decision for
  exactly that request, and writes the audit record.
- **Issuer**: signs tickets and approvals. Its public keys are the executor's configuration.
- **Broker**: gives the executor the credential for one command.

Every message is one JSON object on one line (JSON Lines), UTF-8. Requests and decisions are at most 4096 bytes; an
audit record holds both, so it may be longer. Unknown fields are kept in the audit record and ignored by the
decision. Times are integer seconds since the Unix epoch, UTC.

## Versioning
- Every message carries `spec_version`, a string `MAJOR.MINOR`.
- A minor version only adds optional fields, new `rule` names or new kinds. A receiver ignores fields it does not
  know and keeps them in the audit record.
- A major version may change or remove fields or the order of the rules. A decision core answers a request whose
  major version it does not implement with `defer`, rule `version.unsupported`. It never guesses.
- A decision and an audit record carry the `spec_version` they were written under, which may differ from the request's.
- Before 1.0, any version may break. 0.2 does.

### Unknown kinds
Some fields name a kind from a fixed list: `subject_kind`, `approver.kind`, `presence`, `covers.kind`, `covers.canon`,
`executor_reasons`, `phase`, `no_lease_reason`, `not_run_reason`, `recovery` and `outcome`. When a program meets a kind it does
not know:
- **Whoever writes or decides refuses.** The executor and the issuer never write it. The decision core treats an
  approval with an unknown kind as missing, and a ticket with one as invalid.
- **Whoever reads keeps it.** A reader of the audit log keeps the record, flags the kind, and still checks the chain.
  A request whose last `phase` is unknown counts as unfinished.

## Trace context
`trace_id` (32 lowercase hex digits) and `span_id` (16 lowercase hex digits) follow W3C Trace Context. The client
creates the trace, or continues the one it was given. The executor opens a child span for the decision and one for
the execution, and puts `trace_id` on everything it writes and, where the target accepts one, on the call it makes.
A request without a well-formed `trace_id` is unreadable.

## Policy
Policy is the decision core's configuration. A request cannot set or claim any of it. It holds:
- for each command class: plain or elevated, and `reversible` or `one_way`;
- for each target: its owner, and whether the owner has switched the executor on for it.

### One-way doors
- A class that policy does not declare is `one_way`.
- `reversible` names the operation that undoes it, and that operation has been run at least once as a test. An undo
  nobody has run is a guess, so the class stays `one_way`.
- A `one_way` command always needs its own fresh approval from a person, whatever else has been approved.

### When the executor is required
| Reason | When |
|---|---|
| `boundary` | The target is outside the subject's own lane, or has no recorded owner (then it belongs to the platform) |
| `one_way` | The class is `one_way`, whoever owns the target |
| `opt_in` | Neither of the above; the owner has switched the executor on for this target |

A subject's own lane is what is owned by the person a directed agent acts for, by the autonomous agent itself, or by
the person whose tool it is.

Switching on takes away direct write access to that target; otherwise the executor can be walked around. Switching
off is a command like any other, and it needs an approval from the owner, never from an agent.

## Request (client -> executor -> decision core)
```json
{"spec_version":"0.2","type":"action","request_id":"01JFK2…","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","span_id":"00f067aa0ba902b7",
 "ticket":{"run_id":"r-7c1e","subject":"agent:alpha","subject_kind":"autonomous","owner":"human:jo","scope":["plan.apply"],
           "not_before":1797690000,"expires":1797693600,"issuer":"issuer-1","signature":"…"},
 "command":{"class":"plan.apply","argv":["tool","apply","--plan","p-123"],"target":"env/staging",
            "preconditions":[{"check":"backup.verified","expect":true}],"canon":"v1","digest":"sha256:…"},
 "approvals":[{"approval_id":"a-51","approver":{"kind":"human","id":"human:jo"},"presence":"passkey",
               "covers":{"kind":"operation","canon":"v1","digest":"sha256:…"},
               "approved_at":1797689990,"expires":1797691800,"issuer":"issuer-1","signature":"…"}]}
```
| Field | Meaning |
|---|---|
| `request_id` | Unique per request, chosen by the client. A repeat with the same id gets the first decision again and does not run again |
| `trace_id`, `span_id` | W3C trace context ids, so every system the command touches can log the same ids |
| `ticket` | A short-lived grant for one run: who (`subject`), for whom (`on_behalf_of`), what classes (`scope`), until when. Signed by an issuer. "My ticket was signed by issuer-1" is the attestation |
| `command.class` | The policy class |
| `command.digest` | Hash of `class`, `argv`, `target` and `preconditions` (see [Command digest](#command-digest)). Approvals name this digest, so an approval cannot be moved to another command |
| `approvals` | Zero or more signed statements that an approver allows the command with that digest, once, until a time |

### Agents
| | Directed | Autonomous |
|---|---|---|
| Acts as | a person, on their behalf | itself |
| `on_behalf_of` | that person, always | whoever asked, if anyone did |
| May do | at most what that person may do | what its own role allows |

The issuer sets these fields in the ticket. The agent never does. One person's agent gets nothing of another person's
unless that person grants it.

| New in `ticket` | Meaning | Without it |
|---|---|---|
| `subject_kind` | `directed` or `autonomous`. Required when `subject` is an agent | An agent acting for nobody and one whose `on_behalf_of` was lost look the same, so neither can be refused |
| `owner` | The person answerable for the agent. Required when `subject` is an agent | An autonomous agent does harm and the record names nobody to call |

### Approvals
An approval covers one operation and is used once. Applying one saved plan, named by its digest, is one operation.
An agent, directed or not, is never the approver.

| New in an approval | Meaning | Without it |
|---|---|---|
| `approval_id` | Unique per approval | The same approval can be replayed until it expires, and the record cannot say which one was used |
| `approver.kind`, `approver.id` | `human` now. `policy` (with a `version`) is reserved: an 0.2 decision core treats it as missing | When policies start approving, old records cannot show whether a person or a rule said yes |
| `presence` | How the person showed they were there for this approval: `passkey` or `security_key`. Required for `human` | An agent that holds a person's session can approve its own request |
| `covers.kind`, `covers.canon` | `operation`, and how the digest was computed | A later kind of approval, or a digest over more fields, would be read as today's |
| `approved_at` | When the person said yes | An approval from last week that expires tomorrow cannot be told from one given just now, so `one_way` cannot ask for a fresh one |
| `basis` (optional) | Why trust was given: `score`, `scoring_version`, `evidence` (references). Decides nothing in 0.2 | Scores cannot be checked later against how the change turned out |

An approval is **valid** when all of these hold: the signature is good; every kind is known; the approver is a human
with `presence`; `covers.digest` is the digest of this command; `approved_at` is not in the future; `expires` is; and
no `intent` record in the log has used its `approval_id`. For a `one_way` command it must also be **fresh**:
`approved_at` is at most 900 seconds ago. Policy may set that lower.

The executor does not ask for another decision between reading an allow and flushing its `intent` record. Otherwise
two requests could both be allowed on one approval.

### Preconditions
| New in `command` | Meaning | Without it |
|---|---|---|
| `preconditions` | A list, empty if there are none. `check` names a check the executor has; `expect` is a string, integer or boolean the result must equal | A person approves "if the backup is good", and the command runs whether it is or not |
| `canon` | How `digest` was computed | The digest cannot cover more fields later without changing what old ones meant |

The executor runs the checks right before the command, not at approval time. A check that fails to run, or that the
executor does not have, counts as not met. Anything fuzzier than equality ("backup under an hour old") belongs inside
the check.

### Command digest
`canon` `v1` is the SHA-256 of this JSON object, written with RFC 8785 (sorted keys, no spaces):
```json
{"argv":["tool","apply","--plan","p-123"],"canon":"v1","class":"plan.apply","preconditions":[{"check":"backup.verified","expect":true}],"target":"env/staging"}
```
The executor computes it from the command and never trusts the one in the request.

### Reserved
`plan_id` (string) and `step` (integer, from 1) are optional on a request and decide nothing. Without the
reservation, two implementations would use the names differently, and old steps could not be grouped into plans later.
There is one request and one set of records per step, always; the executor never runs "a plan".

### Stop
A stop request is `{"spec_version":"0.2","type":"stop","request_id":"…","trace_id":"…","reason":"…","by":"human:jo"}`.
After a stop, the decision core allows nothing more for the rest of its life. Starting a new one is a deliberate act.

## Decision (decision core -> executor)
```json
{"spec_version":"0.2","request_id":"01JFK2…","trace_id":"4bf9…","span_id":"53995c3f42cd8ad8","verdict":"allow","rule":"elevated.approved",
 "reason":"ticket valid, approval a-51 covers the command","approval_id":"a-51","executor_reasons":["boundary"],"policy_version":"policy-12","decided_at":1797690042}
```
`verdict` is `allow`, `deny` or `defer`. `defer` means "not now, and here is what is missing" (for example an
approval); the client may send a new request once it has it. Every decision has a `reason` (text for people)
and a `rule` (a stable name for machines).

| New in a decision | Meaning | Without it |
|---|---|---|
| `approval_id` | The approval an allow relied on | A request may carry several, and nobody can tell which one is used up |
| `executor_reasons` | Every reason that applies, from [the table above](#when-the-executor-is-required). Required on an allow. No `one_way` in the list means policy declared the class `reversible` | After policy changes, nobody can tell whether a command was treated as a one-way door when it ran |
| `policy_version` | The policy the core decided under, owners included | The same request gets two verdicts and nobody can tell a policy change from a bug |

Order of rules, first match wins:
1. Stopped -> `deny` (`stopped`).
2. Line unreadable, over the size limit, or without a well-formed `trace_id` -> `defer` (`unreadable`); a major
   version the core does not implement -> `defer` (`version.unsupported`); `command.digest` is not the digest of the
   command -> `defer` (`digest.mismatch`). Never an allow.
3. Ticket missing, badly signed, not yet valid, expired, or its scope lacks the command's class; or an agent's ticket
   without a known `subject_kind`, without `owner`, or `directed` without `on_behalf_of` -> `deny` (`ticket.*`).
4. Elevated or `one_way` class with no valid approval -> `defer` (`approval.missing`).
5. Otherwise -> `allow`.

## What is proved, and what is not
The decision core's specification is written in a proof assistant. These are checked theorems about the **0.1** rules:
- Once a stop has been read, no later verdict is an allow.
- No allow without a valid ticket. No allow for an elevated command without an approval.
- An unreadable line is never allowed.
- The rules are not vacuous: a ticketed plain command, and a ticketed approved elevated command, are allowed.

Not proved today: anything 0.2 adds (one-way doors, single use, freshness, agent kinds); that the compiled program
implements that specification; signature and digest checking (the spec takes "ticket is valid" and "approval is valid"
as inputs computed outside); and anything about the executor, which is ordinary code.
The intended contract of the compiled core is that its only system calls are reads of standard input and writes of
standard output.

## Audit record (executor, append-only)
One record per phase, each flushed to stable storage before the next step starts. If a flush fails, the executor
does not take the next step.
```json
{"spec_version":"0.2","phase":"intent","request_id":"01JFK2…","trace_id":"4bf9…","span_id":"b7ad…","recorded_at":1797690042,"previous":"sha256:…",
 "received_at":1797690041,"request":{…as received…},"decision":{…as received…},"credential":{"broker":"broker-1","role":"role-a"}}
{"spec_version":"0.2","phase":"issued",…,"credential":{"broker":"broker-1","role":"role-a","lease_id":"lease-9f2","subject":"v-role-a-x7"}}
{"spec_version":"0.2","phase":"started",…,"observed":[{"check":"backup.verified","observed":true}]}
{"spec_version":"0.2","phase":"finished",…,"execution":{"started_at":1797690043,"ended_at":1797690071,"exit_status":0,"output_digest":"sha256:…"}}
```
After a crash, the last record is replaced by two, the second written once the target has been checked:
```json
{"spec_version":"0.2","phase":"finished",…,"recovery":"revoked","outcome":"unknown"}
{"spec_version":"0.2","phase":"reconciled",…,"outcome":"applied","observed":[{"check":"plan.applied","observed":"p-123"}]}
```
The steps:
1. **Deny or defer**: write one `finished` record with the request and the decision. Done.
2. **Allow**: write `intent`. This uses up the approval.
3. Ask the broker for the credential, passing `request_id` where the broker takes metadata. Write `issued`.
4. Check that the approval has not expired and, for `one_way`, is still fresh. Run the preconditions. Write `started`.
5. Run the command. Write `finished`.

If step 3 or 4 says no, revoke any credential and write `finished` with `not_run_reason`. A broker that does not
answer has not said no: treat that as a crash after `intent`.

### A request that stops at a phase
| Last record | What it means | What to do |
|---|---|---|
| `intent` | A credential may have been issued. The command did not start | Look it up at the broker by `request_id`, and revoke it |
| `issued` | A live credential exists. The command did not start | Revoke it |
| `started` | The command may have run, wholly or partly | Revoke, then read the target's own log for `subject` |
| `finished` with `outcome` `unknown` | The credential is dealt with. What the command did is not known | Check the target's real state, then write `reconciled` |
| `finished` otherwise, or `reconciled` | Complete | Nothing |

When it starts, the executor does this for every request that is not complete. For the first three it then writes a
`finished` record with `recovery`; after `started`, that record also says `outcome` `unknown`.

`unknown` is never turned into success or failure by guess. It stays until something has checked the target; only then
is `reconciled` written, with what was observed. A check that cannot tell writes nothing.

The executor never runs the command again, and the approval stays used. Another try is a new request, with a new
approval if the class needs one.

### Fields
| New in a record | Meaning | Without it |
|---|---|---|
| `phase` | `intent`, `issued`, `started` or `finished`; `reconciled` only after an `unknown` outcome | A crash leaves one half-filled record, and nobody can tell whether a credential was live or the command had begun |
| `recorded_at` | When this record was written | After a crash, nobody knows since when a credential has been live |
| `credential.broker`, `credential.role` | Where the credential was asked for, and as what | After a crash at `intent`, nobody knows where to look for a credential to revoke |
| `credential.lease_id` | The broker's id for it. Replaces `execution.credential_id` | There is nothing to revoke by |
| `credential.subject` | The name the target system logs for it | The target's log cannot be joined to this record without the broker's help |
| `credential.no_lease_reason` | `static` or `certificate`, when there is no `lease_id` | "A static secret was used" looks the same as "the id was lost" |
| `observed` | What each precondition returned (`null` if it could not run), in the command's order. In `reconciled`: what the checks of the target returned, at least one | The record says the checks passed, or that the change went in, and nobody can see what that rests on |
| `not_run_reason` | `credential_refused`, `approval_expired` or `precondition_failed` | An allowed command that never ran looks like one whose result was lost |
| `recovery` | What happened to the credential after a crash: `revoked`, `none_issued`, `not_revocable`, or `unknown` (a person has to look) | Crashes that were cleaned up look the same as crashes nobody noticed, and each restart does the work again |
| `outcome` | `unknown` in `finished` after a crash at `started`. In `reconciled`: `applied`, `partly_applied` or `not_applied` | A cleaned-up crash reads as complete, and someone assumes the command worked, or runs it twice |

- `credential` holds references only. The executor checks that it is not writing the credential itself.
- `exit_status` is `null` when the command ended without one.
- The target system's log is the fact; this record is the index to it.
- Each request has a permanent page addressed by `request_id`, showing request, decision, execution and trace link.
- Actions that do not go through the executor have no record here. A view that also shows them, from the tools' own
  logs, marks them as such.

### Chain
`previous` is the SHA-256 of the line before it in the log, exactly as written, without the newline. It is `null` on
the first record. There is one chain per executor, so records of different requests may interleave.
[`tools/verify_chain.py`](tools/verify_chain.py) checks it.

This shows an edited, removed or reordered record, as long as a later record exists. It does **not** show records cut
from the end, or a log rewritten from some point on. For that, the newest hash has to be kept somewhere the executor
cannot write.

## What the schemas cannot check
The schemas describe what an 0.2 program may write. These rules compare fields or records, or need something that is
not in the message.

Checked by [`tools/check_examples.py`](tools/check_examples.py):
- the chain; one record per phase, in order; the embedded request and decision are the ones sent;
- `command.digest` is the digest of the command, and the ticket covers its class and time;
- the approval used is in the request, covers that digest, is from a person, had not expired when the command started, and was fresh
  if `one_way`;
- an `approval_id` is used by one `intent` only;
- `observed` equals `expect` for every precondition before `started`;
- a crash at `started` is recorded as `unknown`, and only an `unknown` is reconciled;
- messages are within the size limit.

Not checkable from the messages at all:
- signatures, and that the issuer set `subject_kind` and `owner` and not the agent;
- that `presence` really happened;
- that `executor_reasons` is right, and that no approval was needed when there was none (both need the policy);
- that no credential is in the record;
- that each record was flushed before the next step, and that `reconciled` rests on a real check of the target.

## Open points
1. Approvals: does one also name the run or the agent it was given to? In 0.2 any agent that holds it can use it, once.
2. Approvals: who may approve what? 0.2 says "a person", and only names which one for switching the executor off.
3. Approvals: is anything besides a passkey or security key good enough for `presence`?
4. Approvals: is 900 seconds the right limit for a fresh one?
5. Agents: what is an autonomous agent's own lane: only what it owns itself (0.2), or also what its owner owns?
6. Agents: may a directed agent start another agent, and what does the new one inherit?
7. Agents: when a person leaves or revokes an agent, what happens to its open tickets and approvals?
8. Ownership: where is it recorded, so the core can be given it and agents cannot edit it? What about two owners?
9. Records: where is the newest chain hash kept?
10. Records: can `credential.subject` be sensitive, and should it be hashed then?
11. Records: do common brokers log lease ids readably, and can they look a lease up by `request_id`? Untested. If not, a
    crash at `intent` often ends as `recovery` `unknown`.
12. Records: may a person's finding reconcile an `unknown` outcome, for example after recovering with the executor
    down, and how is that person recorded?
13. Records: how is an unreadable request recorded, is a stop recorded in the chain, and how does the chain go on after
    a crash that left half a line?
14. From 0.1: signature scheme and key distribution for issuers.
15. From 0.1: whether `argv` is free-form or each class fixes a template with typed parameters (safer, more work).
16. From 0.1: how long `request_id` and `approval_id` are remembered.

Multi-step plans (order, partial failure, rollback, who approves one) wait for a concrete use case.

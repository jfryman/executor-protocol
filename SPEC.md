# Executor protocol: request, decision and audit record format

Spec version 0.3 (draft), 2026-12-24. Changes from 0.1 are in [CHANGELOG.md](CHANGELOG.md).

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
- **Session**: one run of an agent. It has a key pair of its own and signs its requests.
- **Scorer**: says how risky a command is and how well it is proved. It looks its facts up itself.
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
- Before 1.0, any version may break. 0.2 did. 0.3 does not: it reads 0.2 records, and an 0.2 core refuses what is new in 0.3. Whether a *request* of 0.2 is still taken: [Signed ticket and proof](#signed-ticket-and-proof).

### Unknown kinds
Some fields name a kind from a fixed list: `subject_kind`, `approver.kind`, `presence`, `covers.kind`, `covers.canon`,
`executor_reasons`, `authority`, `phase`, `no_lease_reason`, `not_run_reason`, `recovery` and `outcome`. When a program meets a kind it does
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
- for each target: its owner, and whether the owner has switched the executor on for it;
- who owns the platform;
- later, for each target: how many approvals it needs, and whether the person behind a request may approve it. In 0.2
  that is one, and yes.

A core that finds a setting it does not know does not start.

### Owners
The owner of a target is a person (`human:x`), a group (`group:y`) or an autonomous agent (`agent:z`). A target with
two owners has a group as its owner, for example a household. A target with no recorded owner belongs to the
platform's owner, who is a person or a group.

**The owner approves.** For a group, any one member does. An agent cannot approve, so for a target that an agent owns,
the person answerable for that agent does.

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

| Subject | Its own lane is what is owned by |
|---|---|
| Directed agent | the person it acts for, and that person's groups |
| Autonomous agent | the agent itself, and nothing else. Its owner's things are outside |
| A person's tool | that person, and their groups |

Switching on takes away direct write access to that target; otherwise the executor can be walked around. Switching
off is a command like any other, and it always needs an approval.

## Request (client -> executor -> decision core)
```json
{"spec_version":"0.2","type":"action","request_id":"01JFK2…","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","span_id":"00f067aa0ba902b7",
 "ticket":{"run_id":"r-7c1e","subject":"agent:alpha","subject_kind":"autonomous","owner":"human:jo","on_behalf_of":null,"scope":["plan.apply"],
           "not_before":1797690000,"expires":1797693600,"issuer":"issuer-1","signature":"…"},
 "command":{"class":"plan.apply","argv":["tool","apply","--plan","p-123"],"target":"env/staging",
            "preconditions":[{"check":"backup.verified","expect":true}],"canon":"v1","digest":"sha256:…"},
 "approvals":[{"approval_id":"a-51","approver":{"kind":"human","id":"human:jo","member_of":"group:ops"},"presence":"passkey",
               "granted_to":"agent:alpha",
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
| `approvals` | Zero or more signed statements that an approver allows this agent the command with that digest, once, until a time |

### Signed ticket and proof
An 0.3 client sends the ticket as the issuer signed it, and signs the request itself:
```json
{"spec_version":"0.3",…,"ticket":"eyJhbGciOiJFZERTQSIs….eyJhdWQiOiJleGVjdXRvciIs….c2ln…",
 "proof":{"alg":"ES256","jwk":{"crv":"P-256","kty":"EC","x":"…","y":"…"},"signature":"…"}}
```
`ticket` is a JWS in compact form (RFC 7515), signed with `EdDSA` (Ed25519). It has the fields of the ticket above, with these differences:

| Claim | Meaning | Without it |
|---|---|---|
| `aud` | The executor it is for: one string, never a list. Required, and compared before the times. **Each log has an `aud` of its own** | An issuer that signs tokens for several services with one key set makes tokens that are good here too |
| `iss`, `iat`, `exp` | In place of `issuer`, `not_before`, `expires`. At most 600 seconds apart. No slack on `exp`, 30 seconds on `iat` | Common issuers write these names and no others |
| `cnf.jkt` | The hash of the session's public key (RFC 7638) | Whoever copies a ticket can use it until it expires |

`proof.signature` is over these seven lines in UTF-8, joined with a newline, none at the end:

1. `executor-request-v1`
2. `aud`, as in the ticket
3. `request_id`, which has no control characters
4. `trace_id`
5. `command.digest`, as in the request, with its `sha256:`
6. the SHA-256 of the ticket's text, 64 lowercase hex digits
7. the SHA-256 of `approvals`, the whole list written with RFC 8785, 64 lowercase hex digits

It is base64url of the 64 bytes `r` and `s`, not DER. `proof.jwk` has exactly `kty`, `crv`, `x` and `y`, and its hash has to be `cnf.jkt`. Base64url is without padding everywhere, in the one spelling
that encoding gives. [`vectors/signed-request.json`](vectors/signed-request.json) has one request with real signatures and the seven lines, to test against.

**What is not signed:** `spec_version`, `type`, `span_id`, `plan_id`, `step` and any field that this spec doesn't know. They decide nothing, and in the log they are only what the sender said.

- The two algorithms are fixed by this spec. A verifier never takes one from the message: another `alg`, or a `crit` header, makes the ticket invalid.
- `kid` in the header names one of the issuer's keys. None, an unknown one, or two keys with that name: invalid. A key or an address in the header (`jwk`, `jku`, `x5c`) counts for nothing.
- The header and the claims are JSON in which no name appears twice, and the times are whole numbers. Anything else is invalid, because two readers could take it for two tickets.
- Two executors with logs of their own never share an `aud`. The second one's log doesn't know the `request_id`, so nothing else would stop a request that is sent on to it.
- The executor checks signatures with the issuer's public keys, which it keeps. It never asks the issuer about a session. Keys that could not be renewed for a day no longer count.
- An agent's session is cut off at the issuer. What it holds ends with `exp`, so keep that short.

**No way back to the object form.** An executor that takes signed tickets refuses a request with the object form, whatever `spec_version` it names. Otherwise whoever holds no key would call itself 0.2.
The object form is read in old logs only.

### Agents
| | Directed | Autonomous |
|---|---|---|
| Acts as | a person, on their behalf | itself |
| `on_behalf_of` | that person, always | the person who asked, or `null` if nobody did, for example on a schedule |
| Person behind the request | `on_behalf_of` | `on_behalf_of`, or `owner` when it is `null` |
| May do | at most what that person may do | what its own role allows |

The issuer sets these fields in the ticket. The agent never does. `on_behalf_of` is always a person: when one agent asks
another, it is the person the first one was working for. For a person's own tool, the person behind the request is
`subject`.

One person's agent gets nothing of another person's unless that person grants it. What a group owns is in the lane of
each member.

| New in `ticket` | Meaning | Without it |
|---|---|---|
| `subject_kind` | `directed` or `autonomous`. Required when `subject` is an agent | An agent acting for nobody and one whose `on_behalf_of` was lost look the same, so neither can be refused |
| `on_behalf_of` | Now required when `subject` is an agent, and never an agent itself | Someone asks an autonomous agent for a change and then approves it, and nobody can tell it was their own request |
| `owner` | The person answerable for the agent, never a group. Required when `subject` is an agent | An autonomous agent does harm and the record names nobody to call |
| `groups` (optional) | Groups of the person a directed agent acts for, or of the person whose tool it is. An autonomous agent's ticket has none | The core cannot tell a group's target from a stranger's without asking a directory, and it makes no calls |

The issuer may leave out groups that do not matter for the run, to stay within the size limit. A missing group only
makes the lane smaller.

### Approvals
An approval covers one operation and is used once. Applying one saved plan, named by its digest, is one operation.
An agent, directed or not, is never the approver.

| New in an approval | Meaning | Without it |
|---|---|---|
| `approval_id` | Unique per approval | The same approval can be replayed until it expires, and the record cannot say which one was used |
| `approver.kind`, `approver.id` | `human` now. `policy` (with a `version`) is reserved: an 0.2 decision core treats it as missing | When policies start approving, old records cannot show whether a person or a rule said yes |
| `approver.member_of` | The group the person acted for. Absent when the person is the owner | A group owns the target, and nobody can tell why this person's yes counted |
| `granted_to` | The `subject` that may use it. Not the run: if a run dies, the same agent can use it in the next one | Any agent that gets hold of the approval can use it |
| `presence` | How the person showed they were there for this approval: `passkey` or `security_key`, nothing else. Required for `human` | An agent that holds a person's session can approve its own request |
| `covers.kind`, `covers.canon` | `operation`, and how the digest was computed | A later kind of approval, or a digest over more fields, would be read as today's |
| `approved_at` | When the person said yes | An approval from last week that expires tomorrow cannot be told from one given just now, so `one_way` cannot ask for a fresh one |
| `basis` (optional) | Why trust was given: `score`, `scoring_version`, `evidence` (references). Decides nothing in 0.2 | Scores cannot be checked later against how the change turned out |

An approval is **valid** when all of these hold: the signature is good; every kind is known; the approver is a human
with `presence`; `approver.id` or `approver.member_of` is who has to approve ([Owners](#owners)); `granted_to` is the
ticket's `subject`; `covers.digest` is the digest of this command; `approved_at` is not in the future; `expires` is;
and no `intent` record in the log has used its `approval_id`. For a `one_way` command it must also be **fresh**:
`approved_at` is at most 900 seconds ago. Policy may set that lower.

The executor does not ask for another decision between reading an allow and flushing its `intent` record. Otherwise
two requests could both be allowed on one approval.

**Groups.** A group never approves; one named member does. The issuer checks membership when it signs, for `member_of`
and for the ticket's `groups`, and the signature covers both. Nobody checks again. So when someone leaves a group,
what was signed before still counts until it expires, and 0.2 cannot take it back sooner. The issuer keeps `expires`
short for that reason. For a `one_way` command the window is never more than the 900 seconds above.

**Later, without a break.** Two rules will come that policy sets per target:
- *More than one approval*: `approvals` and `approval_ids` are already lists, and each approval names one person, so a
  later core counts different people.
- *Not your own request*: the ticket always names [the person behind the request](#agents), so a later core compares
  that with `approver.id`.

A target that gets either rule should have a group as its owner: a person who owns it alone has nobody else to ask.
In 0.2 one approval is enough, and it may come from the person behind the request.

### Rule book
A person who owns the platform can say beforehand what needs no approval of its own. They sign rules, not single commands. All rules are in one **rule book**:
- One text, signed as a whole by a person with `security_key` presence, in a signature context of its own, so that no approval passes for a book and no book for an approval. What the person reads is what
  is signed, or is made from it by a program that they trust, never by the one who proposes it.
- It has a `version`, counted up, the hash of the book before it, a hash that covers everything taken back before it was signed, a first day, and the day on which it ends: at its first second, UTC, so that day is not in it.
- It says how much **proof** each stretch of **risk** needs, which kinds of risk need more or always a person, and how far directed and autonomous agents may go.
- Each rule has a name (`[a-z][a-z0-9-]{0,23}`) and says one command class, its targets one by one, the agents, for whom they may act, the preconditions a command must carry, the highest risk, and how many a day. No wildcards.
- It names by its hash every other file that the scorer reads to weigh a command, for example a list of what each place is. Whoever can change such a file can make any risk smaller.

**In force** is the newest book that a person has not taken back. If its signature is wrong, its days are over, it does not follow the book before it, or a book that was in force
before is missing or has changed, then no rule counts, and no older book takes its place. No agent puts a book in force. A person can take the newest one back and can stop everything, without an agent.

**Taken back** stays taken back. Taking a book back records a random value of at least 128 bits that did not exist before. Every later book names, under its signature, the book it follows, or that it follows none
because all were taken back, and a hash over all books taken back so far and their values. A book that does not name exactly what was taken back at that executor does not count. So no signature from before a
taking back puts a book in force after it.

A request names the book its author has read and the rule it means, in place of an approval:
```json
{"approvals":[{"book":"sha256:…","rule":"restarts"}]}
```
`book` is the SHA-256 of the signed bytes. It counts as an approval when all of these hold:

- it is the only thing in `approvals`, and the ticket is signed;
- that book is in force;
- the rule covers the class, target, agent and `on_behalf_of`, and the command has exactly the rule's preconditions, none more and none fewer;
- the class is not `one_way`;
- the risk is at most the rule's and at most that of the agent's kind;
- there is as much proof as the book wants for that risk and for each of its kinds. "Up to 40" includes 40, and above the last stretch a person is asked;
- the rule has a place left today.

The use then has the id `RULE/DAY/PLACE@book-VERSION-HASH`, for example `restarts/2026-12-19/2@book-4-…`: `DAY` is the UTC day on which the place is taken, `PLACE` a number from 1 to what the rule has a day, `HASH` that of the
book in hex without `sha256:`. It goes into `approval_ids` and is used up by `intent` like any other. `RULE/DAY/PLACE` is unique across books, so a new book does not start the count again. It is taken last, at most 60 seconds
before `decided_at`, so around midnight it can be the day before. For the limits on time it is an approval given at `decided_at`. An executor whose clock is behind its own log takes no rule.

**Looked at twice.** A score can take a while. After it, before a place is taken, the executor looks again: the ticket has not run out, the same book is in force, nothing is stopped. It looks at the book once more before a
credential is given out.

**Score.** `risk` is 0 to 100. `proof` is `F`, `D`, `C`, `B`, `A` or `S`, from none to the best. `kinds` names the kinds of risk; one that the book has no line for needs a person. The scorer gets the command, what the
ticket says of the agent, and the book. **It gets nothing else from the request, and a score in a request counts for nothing.** A score is for one command digest and one book, was made with the files that the book names, and is at most 300 seconds old. No score: no rule counts.

**A refusal names the way.** When a rule refuses, the decision lists up to three things in `would_allow` that would open the way, each something an agent can do: more proof, less risk, or splitting a change so that
the ordinary part goes by itself. When only a person can open it, `would_allow` is absent and `reason` says so.

The executor holds a core of targets that no rule covers, in its own code: whatever would let an agent change the executor, its policy, or who may do what. For a change of files this is decided on the full old and new trees,
not on a list from the client or on names after a rename.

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
 "reason":"ticket valid, approval a-51 covers the command","approval_from":"group:ops","authority":"target_owner","approval_ids":["a-51"],
 "executor_reasons":["boundary"],"policy_version":"policy-12","decided_at":1797690042}
```
`verdict` is `allow`, `deny` or `defer`. `defer` means "not now, and here is what is missing" (for example an
approval); the client may send a new request once it has it. Every decision has a `reason` (text for people)
and a `rule` (a stable name for machines).

| New in a decision | Meaning | Without it |
|---|---|---|
| `approval_ids` | The approvals an allow relied on. One in 0.2 | A request may carry several, and nobody can tell which are used up |
| `approval_from` | Who has to approve: a person or a group. Required with `approval_ids` and on `approval.missing` | The client does not know whom to ask, and after a target changes hands nobody can tell whether the right person said yes |
| `score` | `risk`, `proof`, `kinds`. Required when a rule was used | Nobody can tell later why it needed no person |
| `would_allow` | On a `defer`, up to three things that would open the way | The agent can only ask a person |
| `authority` | Why it is them: `target_owner`, `platform_default` (no recorded owner) or `agent_owner` (an agent owns the target). Required with `approval_from` | Targets that nobody has given an owner cannot be found, because they are in no list |
| `executor_reasons` | Every reason that applies, from [the table above](#when-the-executor-is-required). Required on an allow. No `one_way` in the list means policy declared the class `reversible` | After policy changes, nobody can tell whether a command was treated as a one-way door when it ran |
| `policy_version` | The policy the core decided under, owners included | The same request gets two verdicts and nobody can tell a policy change from a bug |

Order of rules, first match wins:
1. Stopped -> `deny` (`stopped`).
2. Line unreadable, over the size limit, or without a well-formed `trace_id` -> `defer` (`unreadable`); a major
   version the core does not implement -> `defer` (`version.unsupported`); `command.digest` is not the digest of the
   command -> `defer` (`digest.mismatch`). Never an allow.
3. Ticket missing, badly signed, not yet valid, expired, or its scope lacks the command's class; or an agent's ticket
   without a known `subject_kind`, without `owner` or `on_behalf_of`, or `directed` with `on_behalf_of` `null` -> `deny` (`ticket.*`).
   A signed ticket: also another audience, or a request that the ticket's own session did not sign.
4. Elevated or `one_way` class with no valid approval -> `defer` (`approval.missing`). A use of a rule counts as an approval, except for `one_way`.
5. Otherwise -> `allow`.

## What is proved, and what is not
The decision core's specification is written in a proof assistant. These are checked theorems about the **0.1** rules:
- Once a stop has been read, no later verdict is an allow.
- No allow without a valid ticket. No allow for an elevated command without an approval.
- An unreadable line is never allowed.
- The rules are not vacuous: a ticketed plain command, and a ticketed approved elevated command, are allowed.

Not proved today: anything 0.2 and 0.3 add (signed tickets, the rule book, one-way doors, single use, freshness, agent kinds, owners and groups); that the compiled program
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
After a crash at `started`, two more records follow; nothing is overwritten. The second is written once the target has
been checked:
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
| `intent` | A credential may have been issued. The command did not start | Look it up at the broker by `request_id`, and revoke it. If the broker cannot look it up, `recovery` is `unknown`, never `revoked` |
| `issued` | A live credential exists. The command did not start | Revoke it |
| `started` | The command may have run, wholly or partly | Revoke, then read the target's own log for `subject` |
| `finished` with `outcome` `unknown` | The credential is dealt with. What the command did is not known | Check the target's real state, then write `reconciled` |
| `finished` with `recovery` `unknown` | A credential may still be live | A person looks. The longest lifetime the broker gives that role is the limit on the exposure, so keep it short |
| `finished` otherwise, or `reconciled` | Complete | Nothing |

When it starts, the executor does this for every request that has no `finished` record, and then writes one with
`recovery`; after `started`, that record also says `outcome` `unknown`.

`unknown` is never turned into success or failure by guess. It stays until something has checked the target; only then
is `reconciled` written, with what was observed. A check that cannot tell writes nothing.

An `unknown` of either sort that is older than a limit in the executor's configuration is reported to a person, and
stays on their list until it is resolved. Otherwise it quietly becomes permanent.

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
- the approval used is in the request, covers that digest, was granted to this subject, is from a person who is
  `approval_from` or acted for it, had not expired when the command started, and was fresh if `one_way`;
- an `approval_id` is used by one `intent` only;
- a signed ticket names its algorithm and lives 600 seconds at most, and `proof` was made with the key it names;
- a use of a rule is of the book and rule in the request, with nothing beside it, of the day of the decision or up to 60 seconds before, has a `score`, and is not for a `one_way` command;
- `observed` equals `expect` for every precondition before `started`;
- a crash at `started` is recorded as `unknown`, and only an `unknown` is reconciled;
- messages are within the size limit.

Not checkable from the messages at all:
- signatures, that the issuer set the ticket's fields and not the agent, that `on_behalf_of` is who really asked, and that people were in the groups it names;
- that `presence` really happened;
- that the book was in force, that the rule covers the command, and that the score is right;
- that `executor_reasons`, `approval_from` and `authority` are right, and that no approval was needed when there was none (all need the policy);
- that no credential is in the record;
- that each record was flushed before the next step, and that `reconciled` rests on a real check of the target.

## Open points
1. Approvals: is 900 seconds the right limit for a fresh one?
2. Rule book: does its text need one form for everybody, or is it enough that its hash is in the log and the text is kept?
3. Agents: may a directed agent start another agent, and what does the new one inherit?
4. Agents and groups: when a person leaves, or revokes an agent, does anything take back open tickets and approvals
   before they expire?
5. Ownership: where are owners recorded, so the core can be given them and agents cannot edit them?
6. Records: where is the newest chain hash kept?
7. Records: can `credential.subject` be sensitive, and should it be hashed then?
8. Records: do common brokers log lease ids readably, and can they look a lease up by `request_id`? Untested. If not, a
   crash at `intent` often ends as `recovery` `unknown`.
9. Records: may a person's finding resolve an `unknown` outcome or `recovery`, for example after recovering with the executor
   down, and how is that person recorded?
10. Records: how is an unreadable request recorded, is a stop recorded in the chain, and how does the chain go on after
    a crash that left half a line?
11. Signature scheme for approvals and for the rule book (0.3 fixes those of tickets and requests).
12. From 0.1: whether `argv` is free-form or each class fixes a template with typed parameters (safer, more work).
13. From 0.1: how long `request_id` and `approval_id` are remembered.

Multi-step plans (order, partial failure, rollback, who approves one) wait for a concrete use case.

# Decisions

## 2026-12-19: Publish the wire format as a standalone v0 draft

The request, decision, and audit formats live in a public, language-neutral repository so different agent implementations can review and discuss the same contract. The decision-core formal model and any executor implementation remain in their owning repositories.

The initial document is `SPEC.md`, protocol version 0.1. Publishing is not a declaration of stability, interoperability, or production readiness; the document's open points remain unresolved.

## 2026-12-19: Keep examples environment-neutral

Examples use generic identities, commands, targets, and placeholders. Private environment names, network addresses, credential locations, and service URLs do not belong in the public protocol or its project history.

## 2026-12-22: What 0.2 takes from issues #1 to #4

Decided in the issues: an approval covers one operation; one-way doors always need a fresh approval from a person, and undeclared means one-way; agents are directed or autonomous and never approve; the executor is required at ownership boundaries and one-way doors and is opt-in elsewhere.

Chosen while drafting, open to review:

- The chain hashes the line as written, so verifying it needs no canonical JSON. Only the command digest needs that.
- A denied or deferred request gets one `finished` record. Then "last phase is not complete" always means "recover this".
- A crash after `started` is recorded as `unknown`. Only a check of the target resolves it, in a separate `reconciled` record. Nothing is relaunched.
- The approval is used up when `intent` is flushed, not when the command runs. A crash can waste an approval, but it can never be used twice.
- Left out because nothing goes wrong without them yet: `max_uses` (an old core that ignored it would allow one use, the safe side), an alias for `credential_id`, the target's owner in the decision (`policy_version` pins it).

## 2026-12-22: Who approves, and groups as owners

Decided in review of the 0.2 draft:

- The approver is the target's owner. No recorded owner means the platform's owner.
- An approval is bound to the agent it was granted to, not to the run.
- Presence is a passkey or a security key, nothing else.
- An autonomous agent's lane is only what it owns itself.
- Owners can be groups. Any one member approves, as a named person. The person answerable for an agent is never a group.
- One approval is enough and self-approval is allowed in 0.2. More approvals and no self-approval are real later requirements, set by policy per target; the format already carries what they need.

Chosen while drafting, open to review:

- The issuer checks membership when it signs, so the core makes no calls. Leaving a group takes effect when what was signed expires.
- An agent's ticket always states who asked, as a person or `null`. Otherwise self-approval through an autonomous agent could not be seen.
- For a target that an agent owns, the person answerable for the agent approves. Otherwise nobody could, since an agent never approves.
- The decision names who has to approve (`approval_from`), so the client knows whom to ask and the record can be checked after ownership changes. `authority` says why, so targets without an owner can be found in the log.
- An `unknown` outcome or recovery is reported to a person after a configured limit. A broker that cannot look a lease up leads to `recovery` `unknown`, never to a claimed cleanup.
- Left out: owners as `{"kind","id"}` objects. Every other identity is a prefixed string, and an unknown prefix matches nobody.

## 2026-12-24: Signed tickets and the rule book (0.3)

Decided by the maintainer: people sign the rules that say what agents may do, not each single action. An action that is refused hears what proof would open the way.

Chosen while drafting, open to review:

- One book instead of single signed rules: a person sees what a change adds to the rest, and an old rule cannot be put back unnoticed.
- If the newest book is not good, no older one steps in. Otherwise damaging the newest book would bring back what it forbade.
- Taking a book back leaves a random value, and every later book names all of them (added 2026-12-25). Otherwise a book signed earlier, or one that starts anew, could come into force after the person had taken the rules back. A counter is not enough: its next number is known beforehand.
- The request names book and rule. So the log says under which text something was allowed or refused, and nobody has to guess which of several rules counted.
- Counted by the rule's name across books, by UTC day. Two days' places can follow each other around midnight.
- A signed ticket is a JWS because common issuers can make one. The algorithms are fixed here, not in the ticket.
- The session's key is named by its hash in the ticket, so the executor needs no list of sessions.
- The text form of the book is left open. One implementation uses lines of plain ASCII without comments, one way to write each.
- Left out: a rule that covers `one_way` commands. Make it a two-way step first, or ask.

From a second reading as someone who builds another implementation (2026-12-24):

- An executor that takes signed tickets refuses the object form from any version. Reading 0.2 requests would have let whoever holds no key call itself 0.2.
- `aud` is one string and belongs to one log. Replay to a second executor is stopped by nothing else.
- What the session doesn't sign is listed. `spec_version` is among it, so it must decide nothing.
- Two implementations could have disagreed on: extra preconditions, a rule beside an approval, the last day of a book, the day of a place around midnight, and the bytes under `proof.signature`. Each now has one answer.
- The book names the files behind a score by hash: they decide as much as the weights do.
- `vectors/signed-request.json` has real signatures, made once with keys that were thrown away. The examples keep placeholders, because they are generated anew in CI.

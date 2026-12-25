# Examples

Each file is one story: the request, the decision and the audit records, one per line, in the order they happened.
The audit records (the lines with `phase`) form the chain. Names, digests of output and signatures are placeholders;
command digests and the chain are real.

| `valid/` | Shows |
|---|---|
| `normal-run` | An autonomous agent, an approval with a `basis`, a precondition, all four phases |
| `denied` | The ticket does not cover the class. One `finished` record |
| `deferred` | No approval yet, and the target has no recorded owner, so the platform's owner has to approve. One `finished` record |
| `crash-after-intent`, `-issued`, `-started` | The log as a crash leaves it. A crash after `finished` leaves `normal-run` |
| `crash-no-lookup` | The first one after a restart, with a broker that cannot look up by `request_id`. A person has to look |
| `crash-recovered` | The third one after the executor restarted and revoked the credential. What the command did is `unknown` |
| `crash-reconciled` | The same, after the target was checked: a `reconciled` record says the change went in |
| `precondition-failed` | Allowed, but the check said no, so nothing ran |
| `one-way` | Someone asks an autonomous agent. Deferred first; then the owner approves and it runs. A static credential |
| `directed-agent` | Acting for a person on that person's own app, with the executor switched on |
| `group-owner` | A household owns the target. One member's agent asks, another member approves |
| `refused-not-a-member` | The approver acted for another group, so the request is deferred |
| `refused-other-agent` | The approval was granted to another agent, so the request is deferred |
| `signed-ticket` | 0.3: the ticket is a signed text, and the session signs the request |
| `by-rule` | 0.3: the same command twice, let through by a rule of the rule book. Two places of the day |
| `rule-around-midnight` | 0.3: the place was taken at 23:59, the decision came after midnight. A place of the day before is right then |
| `refused-by-rule` | 0.3: too much risk for how little is proved. The decision names what would open the way |
| `unknown-kind-newer-version` | A record from a later version. Kept and flagged |

Each file in `invalid/` is a valid story with one thing wrong. [`expected.json`](expected.json) says which errors each
must give, so a file that fails for another reason fails CI too. Its `own_request` lists the approvals that came from the
person behind the request: allowed in 0.2, but the record has to show it.

```sh
pip install jsonschema
python3 tools/check_examples.py                             # all files against expected.json
python3 tools/verify_chain.py examples/valid/*.jsonl        # the chain only, no dependencies
python3 tools/make_examples.py                              # write the files again after a change
```

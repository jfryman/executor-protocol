#!/usr/bin/env python3
"""Write the example files, so that digests and the chain stay right when a message changes.

Usage: make_examples.py     then look at `git diff`; CI fails if the committed files differ

Every invalid example is a valid story with one thing wrong; the comment says which.
"""
import copy
import hashlib
import json
import pathlib

from check_examples import command_digest

OUT = pathlib.Path(__file__).resolve().parent.parent / "examples"
T0 = 1797690000
TRACE = "4bf92f3577b34da6a3ce929d0e0e4736"


def dump(message):
    return json.dumps(message, separators=(",", ":"), ensure_ascii=False).encode()


def fake_hash(text):
    return "sha256:" + hashlib.sha256(text.encode()).hexdigest()


class Story:
    """The messages of one file, in the order they happened."""

    def __init__(self, version="0.2"):
        self.lines, self.last, self.spans, self.version = [], None, 0, version

    def span(self):
        self.spans += 1
        return f"{0x00f067aa0ba90000 + self.spans:016x}"

    def record(self, asked, phase, at, **fields):
        line = dump({"spec_version": self.version, "phase": phase, "request_id": asked["request_id"], "trace_id": TRACE,
                     "span_id": self.span(), "recorded_at": at, "previous": self.last, **fields})
        self.last = "sha256:" + hashlib.sha256(line).hexdigest()
        self.lines.append(line)

    def ask(self, request, verdict, rule, reason, at, reasons=None, approval=None):
        """The request, the decision, and the first audit record."""
        decision = {"spec_version": "0.2", "request_id": request["request_id"], "trace_id": TRACE, "span_id": self.span(),
                    "verdict": verdict, "rule": rule, "reason": reason}
        if approval:
            decision["approval_id"] = approval
        if reasons:
            decision["executor_reasons"] = reasons
        decision |= {"policy_version": "policy-12", "decided_at": at}
        self.lines += [dump(request), dump(decision)]
        both = {"received_at": at, "request": request, "decision": decision}
        if verdict == "allow":
            self.record(request, "intent", at, **both, credential={"broker": "broker-1", "role": "role-a"})
        else:
            self.record(request, "finished", at, **both)

    def issued(self, request, at, **reference):
        reference = reference or {"lease_id": "lease-9f2", "subject": "v-role-a-x7"}
        self.record(request, "issued", at, credential={"broker": "broker-1", "role": "role-a", **reference})

    def started(self, request, at):
        observed = [{"check": p["check"], "observed": p["expect"]} for p in request["command"]["preconditions"]]
        self.record(request, "started", at, observed=observed)

    def ran(self, request, at, seconds=28):
        self.record(request, "finished", at + seconds, execution={
            "started_at": at, "ended_at": at + seconds, "exit_status": 0, "output_digest": fake_hash("output")})

    def write(self, name):
        path = OUT / f"{name}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"".join(line + b"\n" for line in self.lines))


def ticket(scope, **who):
    who = who or {"subject": "agent:alpha", "subject_kind": "autonomous", "owner": "human:jo"}
    return {"run_id": "r-7c1e", **who, "scope": scope, "not_before": T0, "expires": T0 + 3600,
            "issuer": "issuer-1", "signature": "sig-placeholder"}


def command(cls, argv, target, *preconditions):
    made = {"class": cls, "argv": argv, "target": target,
            "preconditions": [{"check": c, "expect": e} for c, e in preconditions], "canon": "v1"}
    return made | {"digest": command_digest(made)}


def approval(of, name, at, expires, **changes):
    return {"approval_id": name, "approver": {"kind": "human", "id": "human:jo"}, "presence": "passkey",
            "covers": {"kind": "operation", "canon": "v1", "digest": of["digest"]}, "approved_at": at, "expires": expires,
            "issuer": "issuer-1", "signature": "sig-placeholder"} | changes


def request(name, of, *approvals, **who):
    return {"spec_version": "0.2", "type": "action", "request_id": name, "trace_id": TRACE, "span_id": "00f067aa0ba902b7",
            "ticket": ticket([of["class"]], **who), "command": of, "approvals": list(approvals)}


APPLY = command("plan.apply", ["tool", "apply", "--plan", "p-123"], "env/staging", ("backup.verified", True))
WIPE = command("volume.delete", ["tool", "volume", "delete", "v-8"], "env/staging/volume/v-8", ("volume.attached", False))
RESTART = command("service.restart", ["tool", "restart", "app-1"], "env/staging/app-1")
BASIS = {"score": 12, "scoring_version": "scores-4", "evidence": ["runbook:rb-7", "run:r-6f02"]}


def apply_request(name="req-1", approval_id="a-51", **changes):
    return request(name, APPLY, approval(APPLY, approval_id, T0 + 10, T0 + 1800, **changes))


def allowed(asked, reasons=("boundary",), at=T0 + 42, version="0.2", story=None):
    story = story or Story(version)
    name = asked["approvals"][0]["approval_id"] if asked["approvals"] else None
    rule, reason = ("elevated.approved", f"ticket valid, approval {name} covers the command") if name else ("plain", "ticket valid")
    story.ask(asked, "allow", rule, reason, at, list(reasons), name)
    return story


def run(asked, reasons=("boundary",), at=T0 + 42, story=None):
    story = allowed(asked, reasons, at, story=story)
    story.issued(asked, at + 1)
    story.started(asked, at + 2)
    story.ran(asked, at + 2)
    return story


def valid():
    asked = apply_request(basis=BASIS)
    run(asked).write("valid/normal-run")

    outside = request("req-1", APPLY)
    outside["ticket"]["scope"] = ["service.restart"]
    story = Story()
    story.ask(outside, "deny", "ticket.scope", "ticket scope lacks plan.apply", T0 + 42)
    story.write("valid/denied")

    story = Story()
    story.ask(request("req-1", APPLY), "defer", "approval.missing", "plan.apply is elevated; no valid approval", T0 + 42, ["boundary"])
    story.write("valid/deferred")

    story = allowed(asked)
    story.write("valid/crash-after-intent")
    story.issued(asked, T0 + 43)
    story.write("valid/crash-after-issued")
    story.started(asked, T0 + 44)
    story.write("valid/crash-after-started")
    story.record(asked, "finished", T0 + 300, recovery="revoked", outcome="unknown")
    story.write("valid/crash-recovered")
    story.record(asked, "reconciled", T0 + 360, outcome="applied", observed=[{"check": "plan.applied", "observed": "p-123"}])
    story.write("valid/crash-reconciled")

    story = allowed(asked)
    story.issued(asked, T0 + 43)
    story.record(asked, "finished", T0 + 44, observed=[{"check": "backup.verified", "observed": False}], not_run_reason="precondition_failed")
    story.write("valid/precondition-failed")

    # First deferred, although the ticket is fine. The person is asked, says yes, and it runs within the limit.
    story = Story()
    story.ask(request("req-1", WIPE), "defer", "approval.missing", "volume.delete is one_way; no fresh approval from a person",
              T0 + 42, ["boundary", "one_way"])
    asked = request("req-2", WIPE, approval(WIPE, "a-52", T0 + 100, T0 + 400, presence="security_key"))
    allowed(asked, ["boundary", "one_way"], T0 + 110, story=story)
    story.issued(asked, T0 + 111, subject="svc-storage", no_lease_reason="static")
    story.started(asked, T0 + 112)
    story.ran(asked, T0 + 112, 3)
    story.write("valid/one-way")

    # The person's own app, a reversible and plain class, and the owner has switched the executor on for it.
    asked = request("req-1", RESTART, subject="agent:beta", subject_kind="directed", owner="human:jo", on_behalf_of="human:jo")
    run(asked, ["opt_in"]).write("valid/directed-agent")

    # A later version adds a kind. This reader does not know it, keeps the record, and flags it.
    asked = apply_request()
    story = allowed(asked, version="0.3")
    story.issued(asked, T0 + 43, subject="workload-a", no_lease_reason="federated")
    story.started(asked, T0 + 44)
    story.ran(asked, T0 + 44)
    story.write("valid/unknown-kind-newer-version")


def invalid():
    # The second request carries the approval the first one used.
    run(apply_request("req-2"), at=T0 + 142, story=run(apply_request())).write("invalid/approval-used-twice")

    run(apply_request(approver={"kind": "human", "id": "agent:alpha"})).write("invalid/agent-as-approver")
    run(apply_request(approver={"kind": "agent", "id": "agent:alpha"})).write("invalid/agent-as-approver-kind")

    by_policy = approval(WIPE, "a-53", T0 + 10, T0 + 400, approver={"kind": "policy", "id": "risk-policy", "version": "3"}, basis=BASIS)
    del by_policy["presence"]
    run(request("req-1", WIPE, by_policy), ["one_way"]).write("invalid/one-way-policy-approval")

    # Reserved, and a kind from a later version: an 0.2 core treats both as missing, so neither may lead to an allow.
    by_policy = approval(APPLY, "a-56", T0 + 10, T0 + 1800, approver={"kind": "policy", "id": "risk-policy", "version": "3"})
    del by_policy["presence"]
    run(request("req-1", APPLY, by_policy)).write("invalid/policy-approval-reserved")
    asked = apply_request(approver={"kind": "quorum", "id": "council"}) | {"spec_version": "0.3"}
    run(asked).write("invalid/unknown-approver-accepted")

    # Approved an hour ago and not expired: fine for a reversible command, not for a one_way one.
    run(request("req-1", WIPE, approval(WIPE, "a-54", T0 - 3600, T0 + 3600)), ["one_way"]).write("invalid/one-way-stale-approval")

    run(request("req-1", WIPE), ["one_way"]).write("invalid/one-way-no-approval")

    # The approval is for restarting app-1, the command applies a plan.
    run(request("req-1", APPLY, approval(RESTART, "a-55", T0 + 10, T0 + 1800))).write("invalid/approval-other-command")

    asked = apply_request()
    del asked["approvals"][0]["presence"]
    run(asked).write("invalid/approval-without-presence")

    run(request("req-1", RESTART, subject="agent:beta", subject_kind="directed", owner="human:jo"), ["opt_in"]).write(
        "invalid/directed-without-person")

    # argv was changed after the digest was made.
    asked = apply_request()
    asked["command"] = copy.deepcopy(APPLY) | {"argv": ["tool", "apply", "--plan", "p-999"]}
    run(asked).write("invalid/command-changed")

    asked = apply_request()
    story = allowed(asked)
    story.issued(asked, T0 + 43)
    story.record(asked, "started", T0 + 44, observed=[{"check": "backup.verified", "observed": False}])
    story.ran(asked, T0 + 44)
    story.write("invalid/precondition-ignored")

    story = allowed(asked)
    story.started(asked, T0 + 44)
    story.ran(asked, T0 + 44)
    story.write("invalid/phase-skipped")

    story = allowed(asked)
    story.issued(asked, T0 + 43, subject="svc-storage")
    story.started(asked, T0 + 44)
    story.ran(asked, T0 + 44)
    story.write("invalid/no-lease-no-reason")

    # The same kind as in valid/unknown-kind-newer-version, but written by an 0.2 executor, which must refuse.
    story = allowed(asked)
    story.issued(asked, T0 + 43, subject="workload-a", no_lease_reason="federated")
    story.write("invalid/unknown-kind-written")

    def crashed():
        story = allowed(asked)
        story.issued(asked, T0 + 43)
        story.started(asked, T0 + 44)
        return story

    # After a crash: run again, call it done, or say what happened without having looked.
    story = crashed()
    story.started(asked, T0 + 300)
    story.ran(asked, T0 + 300)
    story.write("invalid/crash-run-again")
    story = crashed()
    story.record(asked, "finished", T0 + 300, recovery="revoked")
    story.write("invalid/crash-outcome-missing")
    story = crashed()
    story.record(asked, "finished", T0 + 300, recovery="revoked", outcome="applied")
    story.write("invalid/crash-outcome-guessed")
    story = crashed()
    story.record(asked, "finished", T0 + 300, recovery="revoked", outcome="unknown")
    story.record(asked, "reconciled", T0 + 360, outcome="applied", observed=[])
    story.write("invalid/reconciled-without-check")

    # One record was edited afterwards.
    story = run(asked)
    story.lines[3] = story.lines[3].replace(b"lease-9f2", b"lease-000")
    story.write("invalid/record-edited")


if __name__ == "__main__":
    valid()
    invalid()

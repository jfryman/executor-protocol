#!/usr/bin/env python3
"""Check the examples: schemas, the chain, and the rules a schema cannot express. Needs `jsonschema`.

Usage: check_examples.py [FILE...]     without files: check examples/ against examples/expected.json

This checks messages after the fact. It is not a decision core and not an executor.
"""
import hashlib
import json
import pathlib
import sys

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

import verify_chain

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCHEMAS = {n: json.loads((ROOT / f"schema/{n}.schema.json").read_text()) for n in ("request", "stop", "decision", "audit")}
REGISTRY = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in SCHEMAS.values())
PHASES = ["intent", "issued", "started", "finished", "reconciled"]
MAX_BYTES, FRESH_SECONDS, KNOWN_MINOR = 4096, 900, 2
KINDS = {"kind", "presence", "canon", "subject_kind", "phase", "no_lease_reason", "not_run_reason", "recovery", "outcome", "executor_reasons", "authority"}


def command_digest(command):
    """canon v1: RFC 8785. For strings, integers and booleans that is what json.dumps gives with these options."""
    covered = {k: command[k] for k in ("argv", "class", "preconditions", "target")} | {"canon": "v1"}
    text = json.dumps(covered, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(text.encode()).hexdigest()


def person_behind(ticket):
    """Who asked, for telling whether an approval was for one's own request. SPEC.md, "Agents"."""
    if ticket["subject"].startswith("human:"):
        return ticket["subject"]
    return ticket["on_behalf_of"] or ticket["owner"]


def is_unknown_kind(error):
    return error.validator == "enum" and any(part in KINDS for part in list(error.absolute_path)[-2:])


def schema_errors(name, message):
    """Split schema errors into (errors, flags): an unknown kind from a newer version is kept and flagged."""
    errors, flags = set(), set()
    newer = int(message.get("spec_version", "0.0").split(".")[1]) > KNOWN_MINOR
    for error in Draft202012Validator(SCHEMAS[name], registry=REGISTRY).iter_errors(message):
        where = "/".join(map(str, error.absolute_path))
        if newer and is_unknown_kind(error):
            flags.add(f"unknown kind: {where} = {error.instance}")
        else:
            errors.add(f"schema: {name} /{where}")
    return errors, flags


def check_allowed(request, decision):
    """Rules for a request that was allowed. Return (errors, approvals used)."""
    errors, ticket, command = set(), request["ticket"], request["command"]
    now = decision["decided_at"]
    if command["digest"] != command_digest(command):
        errors.add("digest: command.digest is not the digest of the command")
    if command["class"] not in ticket["scope"] or not ticket["not_before"] <= now < ticket["expires"]:
        errors.add("ticket: does not cover this class at this time")
    wanted = decision.get("approval_ids", [])
    approvals = [a for a in request["approvals"] if a["approval_id"] in wanted]
    if len(approvals) != len(wanted):
        errors.add("approval: the one used is not in the request")
    for approval in approvals:
        errors |= check_approval(approval, request, decision)
    return errors, approvals


def check_approval(approval, request, decision):
    errors, approver, covers = set(), approval["approver"], approval["covers"]
    if approver["kind"] == "policy" and "one_way" in decision["executor_reasons"]:
        errors.add("approval: one_way needs a person")
    elif approver["kind"] != "human" or approval["presence"] not in ("passkey", "security_key") \
            or (covers["kind"], covers["canon"]) != ("operation", "v1"):
        errors.add("approval: has a kind that counts as missing")
    elif decision["approval_from"] not in (approver["id"], approver.get("member_of")):
        errors.add("approval: not from the owner")
    if approval["granted_to"] != request["ticket"]["subject"]:
        errors.add("approval: granted to another agent")
    if covers["digest"] != command_digest(request["command"]):
        errors.add("approval: covers another command")
    if approval["approved_at"] > decision["decided_at"]:
        errors.add("approval: given after the decision")
    return errors


def check(path):
    """Return (errors, flags, {request_id: last phase}, approvals given to one's own request) for one file."""
    lines = path.read_bytes().splitlines()
    errors, flags, sent, decided, seen, used = set(), set(), {}, {}, {}, set()
    try:
        verify_chain.verify(lines)
    except ValueError:
        errors.add("chain: previous does not match")
    for line in lines:
        message = json.loads(line)
        name = "audit" if "phase" in message else "decision" if "verdict" in message else \
            "stop" if message.get("type") == "stop" else "request"
        found, flagged = schema_errors(name, message)
        errors |= found
        flags |= flagged
        if name != "audit" and len(line) > MAX_BYTES:
            errors.add("size: over 4096 bytes")
        rid = message.get("request_id")
        if name == "request":
            sent[rid] = message
        elif name == "decision":
            decided[rid] = message
        elif name == "audit":
            state = seen.setdefault(rid, {"phase": None})
            if not found:
                errors |= check_record(message, state, used)
            if "request" in message and (message["request"], message["decision"]) != (sent.get(rid), decided.get(rid)):
                errors.add("record: request or decision is not the one sent")
            state["phase"] = message.get("phase")
            state["last"] = f"{state['phase']}, outcome unknown" if message.get("outcome") == "unknown" else state["phase"]
    own = [a["approval_id"] for state in seen.values() for a in state.get("approvals", [])
           if a["approver"]["id"] == state["person"]]
    return errors, flags, {rid: state["last"] for rid, state in seen.items()}, own


def check_record(record, state, used):
    errors, phase, before = set(), record["phase"], state["phase"]
    if phase not in PHASES:
        return errors
    if phase == "finished":
        ran, recovered = "execution" in record, "recovery" in record
        in_order = before == "started" if ran else before in PHASES[:3] if recovered else \
            before in ("intent", "issued") if "not_run_reason" in record else before is None
        if in_order and recovered and (before == "started") != ("outcome" in record):
            return {"outcome: a crash at started, and only that, is unknown"}
    elif phase == "reconciled":
        in_order = state.get("last") == "finished, outcome unknown"
    else:
        in_order = before == (PHASES[PHASES.index(phase) - 1] if phase != "intent" else None)
    if not in_order:
        return {f"phase: {phase} after {state.get('last')}"}
    if phase == "intent":
        request, decision = record["request"], record["decision"]
        if schema_errors("request", request)[0]:
            return errors  # reported on the request's own line
        errors, approvals = check_allowed(request, decision)
        state.update(approvals=approvals, person=person_behind(request["ticket"]), wanted=request["command"]["preconditions"],
                     one_way="one_way" in decision["executor_reasons"])
        for approval in approvals:
            if approval["approval_id"] in used:
                errors.add("approval: used twice")
            used.add(approval["approval_id"])
    if phase == "started" and "wanted" in state:
        wanted = [(p["check"], type(p["expect"]), p["expect"]) for p in state["wanted"]]
        if wanted != [(o["check"], type(o["observed"]), o["observed"]) for o in record["observed"]]:
            errors.add("precondition: started although one was not met")
        for approval in state["approvals"]:
            if record["recorded_at"] >= approval["expires"]:
                errors.add("approval: expired before the start")
            if state["one_way"] and record["recorded_at"] - approval["approved_at"] > FRESH_SECONDS:
                errors.add("approval: one_way needs a fresh one")
    return errors


def main(paths):
    if paths:
        failed = False
        for path in map(pathlib.Path, paths):
            errors, flags, phases, own = check(path)
            failed |= bool(errors)
            print(path, *(f"ERROR {e}" for e in sorted(errors)), *(f"FLAG {f}" for f in sorted(flags)), phases,
                  f"own request approved with: {own}", sep="\n  ")
        return failed
    expected = json.loads((ROOT / "examples/expected.json").read_text())
    found = {str(p.relative_to(ROOT / "examples")): p for p in sorted((ROOT / "examples").rglob("*.jsonl"))}
    failed = set(found) != set(expected)
    if failed:
        print("files and expected.json differ:", sorted(set(found) ^ set(expected)))
    for name in sorted(set(found) & set(expected)):
        errors, flags, phases, own = check(found[name])
        want = expected[name]
        good = errors == set(want.get("errors", [])) and flags == set(want.get("flags", []))
        if "last" in want:
            good &= list(phases.values()) == want["last"]
        good &= own == want.get("own_request", own)
        if name.startswith("invalid/"):
            good &= bool(errors)
        failed |= not good
        result = "; ".join(sorted(errors)) or "valid, last: " + "; ".join(phases.values())
        print("ok   " if good else "WRONG", name, "->", result, *(f"[{f}]" for f in sorted(flags)))
    return failed


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

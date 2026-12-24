#!/usr/bin/env python3
"""Check vectors/signed-request.json: real signatures, made once. Needs `openssl` 3 and nothing else.

An implementation is right about tickets and proofs if it takes this request at the time `at`, and refuses it after each of the changes below.
"""
import base64
import copy
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

VECTOR = pathlib.Path(__file__).resolve().parent.parent / "vectors/signed-request.json"
# What comes before the key itself in the usual form of a public key (DER).
SPKI = {"Ed25519": bytes.fromhex("302a300506032b6570032100"),
        "P-256": bytes.fromhex("3059301306072a8648ce3d020106082a8648ce3d03010703420004")}


def unpacked(text):
    data = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    if base64.urlsafe_b64encode(data).rstrip(b"=").decode() != text:
        raise ValueError("base64url in another spelling")
    return data


def canonical(value):
    """RFC 8785. For strings, integers and booleans that is what json.dumps gives with these options."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def der_number(data):
    data = data.lstrip(b"\0") or b"\0"
    data = b"\0" + data if data[0] & 128 else data
    return b"\x02" + bytes([len(data)]) + data


def good(curve, public, signature, message):
    if len(signature) != 64:
        return False
    if curve == "P-256":
        numbers = der_number(signature[:32]) + der_number(signature[32:])
        signature = b"\x30" + bytes([len(numbers)]) + numbers
    with tempfile.TemporaryDirectory() as folder:
        for name, data in (("key", SPKI[curve] + public), ("signature", signature), ("message", message)):
            pathlib.Path(folder, name).write_bytes(data)
        digest = ["-digest", "sha256"] if curve == "P-256" else []
        return subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-keyform", "DER", "-inkey", "key", "-rawin", *digest,
                               "-in", "message", "-sigfile", "signature"], cwd=folder, capture_output=True).returncode == 0


def signed_lines(request, audience):
    return ["executor-request-v1", audience, request["request_id"], request["trace_id"], request["command"]["digest"],
            hashlib.sha256(request["ticket"].encode()).hexdigest(), hashlib.sha256(canonical(request["approvals"])).hexdigest()]


def takes(request, audience, keys, now):
    """Only what is about signatures; the rest of a request is in check_examples.py."""
    head, body, signature = request["ticket"].split(".")
    named, claims, jwk = json.loads(unpacked(head)), json.loads(unpacked(body)), request["proof"]["jwk"]
    key, = [key for key in keys if key["kid"] == named["kid"]]
    return (named["alg"] == "EdDSA" and good("Ed25519", unpacked(key["x"]), unpacked(signature), f"{head}.{body}".encode())
            and claims["aud"] == audience and claims["iat"] - 30 <= now < claims["exp"]
            and base64.urlsafe_b64encode(hashlib.sha256(canonical(jwk)).digest()).rstrip(b"=").decode() == claims["cnf"]["jkt"]
            and good("P-256", unpacked(jwk["x"]) + unpacked(jwk["y"]), unpacked(request["proof"]["signature"]),
                     "\n".join(signed_lines(request, audience)).encode()))


def main():
    vector = json.loads(VECTOR.read_text())
    request, audience, keys, now = vector["request"], vector["audience"], vector["issuer_keys"], vector["at"]
    head, body, _ = request["ticket"].split(".")
    results = [("as it is", takes(request, audience, keys, now)), ("the lines", signed_lines(request, audience) == vector["signed_lines"]),
               ("the claims", json.loads(unpacked(body)) == vector["claims"])]

    def no(name, change=lambda request: None, audience=audience, now=now):
        other = copy.deepcopy(request)
        change(other)
        results.append((name, not takes(other, audience, keys, now)))
    no("another request_id", lambda r: r.update(request_id="req-2"))
    no("another trace_id", lambda r: r.update(trace_id="0" * 32))
    no("another command", lambda r: r["command"].update(digest="sha256:" + "0" * 64))
    no("another rule", lambda r: r["approvals"][0].update(rule="other"))
    no("another executor", audience="executor-2")
    no("too late", now=vector["claims"]["exp"])
    changed = base64.urlsafe_b64encode(json.dumps({**vector["claims"], "subject": "agent:beta"}).encode()).rstrip(b"=").decode()
    no("another subject", lambda r: r.update(ticket=".".join((head, changed, request["ticket"].split(".")[2]))))
    no("another session's key", lambda r: r["proof"]["jwk"].update(x=r["proof"]["jwk"]["y"]))
    for name, right in results:
        print("ok   " if right else "WRONG", name)
    return not all(right for _, right in results)


if __name__ == "__main__":
    sys.exit(main())

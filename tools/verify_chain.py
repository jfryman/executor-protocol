#!/usr/bin/env python3
"""Verify the hash chain of an audit log. Standard library only.

Usage: verify_chain.py FILE...

`previous` is the SHA-256 of the record line before it, exactly as written, without the newline; null on the first.
Lines without `phase` (the requests and decisions in the example files) are not part of the chain and are skipped.
"""
import hashlib
import json
import sys


def verify(lines):
    """Return (number of records, hash of the last one). Raise ValueError at the first broken link."""
    count, last = 0, None
    for number, line in enumerate(lines, 1):
        line = line.rstrip(b"\n")
        record = json.loads(line)
        if "phase" not in record:
            continue
        if record["previous"] != last:
            raise ValueError(f"line {number}: previous is {record['previous']}, expected {last}")
        last = "sha256:" + hashlib.sha256(line).hexdigest()
        count += 1
    return count, last


if __name__ == "__main__":
    failed = not sys.argv[1:]
    for path in sys.argv[1:]:
        try:
            with open(path, "rb") as log:
                count, last = verify(log)
            print(f"ok      {path}: {count} records, newest {last}")
        except (ValueError, KeyError) as error:
            failed = True
            print(f"BROKEN  {path}: {error}")
    sys.exit(failed)

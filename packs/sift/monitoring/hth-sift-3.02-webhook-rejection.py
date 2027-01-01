#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: sift-3.2
#   guide: https://howtoharden.com/guides/sift/#sift/tm-3-2/monitor-sift-3-2-webhook-rejection
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, an approval file and a capture
# Source (reviewed 2027-01-01): https://developers.sift.com/docs
# HTH Guide Excerpt: begin monitor-sift-3-2-webhook-rejection
"""Check that your webhook receiver refused every forged delivery.

Usage: check.py approval.json < probes.json
approval: {"review_at", "max_age_hours"}
probes:   output of the 3.2 rejection test against your staging receiver.
PASS: the unsigned and the wrongly signed delivery both got 401 or 403.
FAIL: names the forged delivery that was accepted (any 2xx status).
UNKNOWN: a probe is missing, something else answered, or the test is old.
A pass does not show that genuine Sift deliveries are accepted. Check that too.
"""
import json
import sys
from datetime import datetime


def instant(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.utcoffset() is None:
        raise ValueError("timestamp lacks zone")
    return stamp


def fresh(approval, *times):
    """Every capture time must fall inside the approved review window."""
    hours = approval["max_age_hours"]
    if type(hours) is not int or hours <= 0 or not times:
        raise ValueError("bad review window")
    review = instant(approval["review_at"])
    return all(0 <= (review - instant(t)).total_seconds() <= hours * 3600 for t in times)


def assess(approval, capture):
    status = {p["probe"]: p["http_status"] for p in capture["probes"]}
    bad = ["accepted: " + name for name, code in status.items() if 200 <= code < 300]
    if bad:
        return "FAIL", bad
    refused = all(status.get(name) in (401, 403) for name in ("unsigned", "wrong-key"))
    return ("PASS" if refused and fresh(approval, capture["captured_at"]) else "UNKNOWN"), []


def main():
    try:
        if len(sys.argv) != 2:
            raise ValueError("expected the approval file")
        with open(sys.argv[1], encoding="utf-8") as stream:
            approval = json.load(stream)
        verdict, notes = assess(approval, json.load(sys.stdin))
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
        verdict, notes = "UNKNOWN", []
    print(verdict)
    for note in sorted(set(notes)):
        print("  " + note)
    return {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict]


if __name__ == "__main__":
    sys.exit(main())
# HTH Guide Excerpt: end monitor-sift-3-2-webhook-rejection

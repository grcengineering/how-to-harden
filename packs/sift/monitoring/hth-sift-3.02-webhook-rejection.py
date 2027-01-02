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
UNKNOWN: a probe is missing or repeated, something else answered, or the test is
old. Every row counts, so a later refusal cannot hide an earlier acceptance.
A pass does not show that genuine Sift deliveries are accepted. Check that too.
"""
import json
import sys
from datetime import datetime, timezone


def instant(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.utcoffset() is None:
        raise ValueError("timestamp lacks zone")
    return stamp


def fresh(approval, now, *times):
    """The review is recent by the clock, and every capture time falls inside its window."""
    hours = approval["max_age_hours"]
    if type(hours) is not int or hours <= 0 or not times:
        raise ValueError("bad review window")
    review, window = instant(approval["review_at"]), hours * 3600
    # An approval file that nobody updates goes stale too, not only the capture.
    return 0 <= (now - review).total_seconds() <= window and \
        all(0 <= (review - instant(t)).total_seconds() <= window for t in times)


def arguments(count):
    """The file arguments, then an optional "--now <time>" for offline tests."""
    args, now = sys.argv[1:], datetime.now(timezone.utc)
    if len(args) == count + 2 and args[count] == "--now":
        args, now = args[:count], instant(args[count + 1])
    if len(args) != count:
        raise ValueError("wrong arguments")
    return args, now


def assess(approval, capture, now):
    rows = [(p["probe"], p["http_status"]) for p in capture["probes"]]
    bad = ["accepted: " + name for name, code in rows if 200 <= code < 300]
    if bad:
        return "FAIL", bad
    status = dict(rows)
    if len(status) != len(rows):
        return "UNKNOWN", ["a probe appears more than once"]
    refused = all(status.get(name) in (401, 403) for name in ("unsigned", "wrong-key"))
    return ("PASS" if refused and fresh(approval, now, capture["captured_at"]) else "UNKNOWN"), []


def main():
    try:
        (path,), now = arguments(1)
        with open(path, encoding="utf-8") as stream:
            approval = json.load(stream)
        verdict, notes = assess(approval, json.load(sys.stdin), now)
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
        verdict, notes = "UNKNOWN", []
    print(verdict)
    for note in sorted(set(notes)):
        print("  " + note)
    return {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict]


if __name__ == "__main__":
    sys.exit(main())
# HTH Guide Excerpt: end monitor-sift-3-2-webhook-rejection

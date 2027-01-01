#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: sift-2.3
#   guide: https://howtoharden.com/guides/sift/#sift/tm-2-3/monitor-sift-2-3-key-scope
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, an approval file and a capture
# Source (reviewed 2027-01-01): https://developers.sift.com/docs/curl/privacy-rights-api/overview
# HTH Guide Excerpt: begin monitor-sift-2-3-key-scope
"""Check that only approved keys can reach the Privacy Rights API.

Usage: check.py approval.json < probes.json
approval: {"review_at", "max_age_hours", "keys": ["events-service", ...], "privacy_keys": ["privacy-job"]}
probes:   output of the 2.3 permission probe, with one entry per key name.
Sift documents 403 for a key without the permission and 404 for a request that
does not exist, which only a permitted key is told.
PASS: every key answered as approved. FAIL: names the key that can do more.
UNKNOWN: a key was not probed, another status came back, or the probe is old.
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


def names(value):
    """A non-empty list of distinct, non-empty strings, as a set."""
    if type(value) is not list or not value or not all(isinstance(v, str) and v for v in value):
        raise ValueError("expected a list of names")
    if len(set(value)) != len(value):
        raise ValueError("duplicate name")
    return set(value)


def assess(approval, capture):
    keys, privileged = names(approval["keys"]), names(approval["privacy_keys"])
    status = {p["key"]: p["http_status"] for p in capture["probes"]}
    bad = ["can reach user records: " + k for k, code in status.items()
           if code in (200, 404) and k not in privileged]
    if bad:
        return "FAIL", bad
    # A 403 for a privileged key too means the account lacks the API: no proof either way.
    answered = all(status.get(k) == 403 for k in keys - privileged) and \
        all(status.get(k) in (200, 404) for k in privileged)
    return ("PASS" if answered and fresh(approval, capture["captured_at"]) else "UNKNOWN"), []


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
# HTH Guide Excerpt: end monitor-sift-2-3-key-scope

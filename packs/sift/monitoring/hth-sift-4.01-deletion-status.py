#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: sift-4.1
#   guide: https://howtoharden.com/guides/sift/#sift/tm-4-1/monitor-sift-4-1-deletion-status
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, an approval file and a capture
# Source (reviewed 2027-01-01): https://developers.sift.com/docs/curl/privacy-rights-api/overview
# HTH Guide Excerpt: begin monitor-sift-4-1-deletion-status
"""Check that Sift approved every deletion request you made.

Usage: check.py approval.json < statuses.json
approval: {"review_at", "max_age_hours", "request_ids": [...]}
statuses: output of the 4.1 script's --status mode.
PASS: Sift marked every request ACCEPT. Sift describes that as "approved to move
forward" and documents no finished state, so confirm the result with control 4.2.
FAIL: counts requests Sift rejected or cannot place.
UNKNOWN: some are still in review, unknown to Sift, or missing from the answer.
"""
import json
import sys
from collections import Counter
from datetime import datetime

REJECTED = ("FRAUDULENT", "ID_FAILURE", "LOCATION_UNKNOWN", "FAILED")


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
    wanted = names(approval["request_ids"])
    status = {r["request_id"]: r["request_status"] for r in capture["response"]["requests"]}
    counts = Counter(status.get(i, "MISSING") for i in wanted)
    notes = [f"{state}: {count}" for state, count in counts.items()]
    if any(counts[state] for state in REJECTED):
        return "FAIL", notes
    if set(counts) != {"ACCEPT"} or not fresh(approval, capture["captured_at"]):
        return "UNKNOWN", notes
    return "PASS", []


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
# HTH Guide Excerpt: end monitor-sift-4-1-deletion-status

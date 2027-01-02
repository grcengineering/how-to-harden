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
UNKNOWN: some are still in review, unknown to Sift, missing from the answer, or
listed twice with different states. Every row counts: a rejected row is a FAIL
even when another row for the same request says ACCEPT.
"""
import json
import sys
from collections import Counter
from datetime import datetime, timezone

REJECTED = ("FRAUDULENT", "ID_FAILURE", "LOCATION_UNKNOWN", "FAILED")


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


def names(value):
    """A non-empty list of distinct, non-empty strings, as a set."""
    if type(value) is not list or not value or not all(isinstance(v, str) and v for v in value):
        raise ValueError("expected a list of names")
    if len(set(value)) != len(value):
        raise ValueError("duplicate name")
    return set(value)


def assess(approval, capture, now):
    wanted = names(approval["request_ids"])
    states = {}
    for row in capture["response"]["requests"]:
        states.setdefault(row["request_id"], set()).add(row["request_status"])
    # One state per request. A request listed with two states is CONFLICTING.
    counts = Counter(next(iter(states[i])) if len(states.get(i, ())) == 1 else
                     "CONFLICTING" if i in states else "MISSING" for i in wanted)
    notes = [f"{state}: {count}" for state, count in counts.items()]
    rejected = sum(1 for i in wanted if states.get(i, set()) & set(REJECTED))
    if rejected:
        hidden = rejected - sum(counts[state] for state in REJECTED)
        return "FAIL", notes + ([f"rejected in a conflicting row: {hidden}"] if hidden else [])
    if set(counts) != {"ACCEPT"} or not fresh(approval, now, capture["captured_at"]):
        return "UNKNOWN", notes
    return "PASS", []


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
# HTH Guide Excerpt: end monitor-sift-4-1-deletion-status

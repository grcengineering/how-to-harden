#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: sift-1.6
#   guide: https://howtoharden.com/guides/sift/#sift/tm-1-6/monitor-sift-1-6-event-fields
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, an approval file and a capture
# Source (reviewed 2027-01-01): https://developers.sift.com/docs/curl/events-api/overview
# HTH Guide Excerpt: begin monitor-sift-1-6-event-fields
"""Check that recorded Events API bodies hold only approved events and fields.

Usage: check.py approval.json < bodies.json
approval: {"review_at", "max_age_hours", "events": {"$login": ["$user_id", ...]}}
bodies:   {"captured_at", "bodies": [...]}, recorded in staging at your egress proxy
          with the value of $api_key removed.
PASS: every body matches. FAIL: lists the event or field nobody approved.
UNKNOWN: an approved event was never seen, or the capture is out of date.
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


def paths(value, prefix=""):
    """Dotted names of every value that is present, without the values."""
    if isinstance(value, dict):
        return set().union(*(paths(v, f"{prefix}.{k}" if prefix else k) for k, v in value.items()))
    if isinstance(value, list):
        return set().union(*(paths(v, prefix) for v in value))
    return {prefix}


def assess(approval, capture):
    events = {event: names(fields) for event, fields in approval["events"].items()}
    bad, seen = [], set()
    for body in capture["bodies"]:
        event = body["$type"]
        if event not in events:
            bad.append("unapproved event: " + event)
            continue
        seen.add(event)
        extra = paths(body) - events[event] - {"$type", "$api_key", "$time"}
        bad += [f"unnamed field: {event} {name}" for name in extra]
    if bad:
        return "FAIL", bad
    complete = events and seen == set(events) and fresh(approval, capture["captured_at"])
    return ("PASS" if complete else "UNKNOWN"), []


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
# HTH Guide Excerpt: end monitor-sift-1-6-event-fields

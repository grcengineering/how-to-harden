#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: sift-1.5
#   guide: https://howtoharden.com/guides/sift/#sift/tm-1-5/monitor-sift-1-5-mobile-unnamed-fields
#   profile: L3
#   mode: read-only
#   requires: Python 3.11+, an approval file and a capture
# Source (reviewed 2027-01-01): https://github.com/SiftScience/sift-ios
# HTH Guide Excerpt: begin monitor-sift-1-5-mobile-unnamed-fields
"""Check that what your relay forwards to Sift holds only the fields you named.

Usage: check.py approval.json < forwarded.json
approval:  {"review_at", "max_age_hours", "fields": ["time", "ios_app_state.sdk_version", ...]}
forwarded: the unzipped body the relay sent on, captured after the relay.
PASS: every field is named. FAIL: lists each one that is not.
UNKNOWN: nothing was forwarded, or the capture is out of date.
"""
import json
import sys
from datetime import datetime
from datetime import datetime, timezone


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


def event_times(events):
    return [datetime.fromtimestamp(e["time"] / 1000, timezone.utc).isoformat() for e in events]


def paths(value, prefix=""):
    """Dotted names of every value that is present, without the values."""
    if isinstance(value, dict):
        return set().union(*(paths(v, f"{prefix}.{k}" if prefix else k) for k, v in value.items()))
    if isinstance(value, list):
        return set().union(*(paths(v, prefix) for v in value))
    return {prefix}


def assess(approval, upload):
    allowed, events = names(approval["fields"]), upload["data"]
    extra = paths(events) - allowed
    if extra:
        return "FAIL", ["unnamed field: " + name for name in extra]
    return ("PASS" if events and fresh(approval, *event_times(events)) else "UNKNOWN"), []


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
# HTH Guide Excerpt: end monitor-sift-1-5-mobile-unnamed-fields

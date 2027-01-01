#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: sift-1.4
#   guide: https://howtoharden.com/guides/sift/#sift/tm-1-4/monitor-sift-1-4-mobile-location
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, an approval file and a capture
# Source (reviewed 2027-01-01): https://github.com/SiftScience/sift-ios
# HTH Guide Excerpt: begin monitor-sift-1-4-mobile-location
"""Check that a mobile upload holds no location and only approved screen names.

Usage: check.py approval.json < upload.json
approval: {"review_at", "max_age_hours", "screens": ["signup", "other", ...]}
upload:   the unzipped body the app sends to .../mobile_events: {"data": [...]}
Capture it on a test device that HAS granted location permission.
PASS: no location anywhere and every screen name is approved.
FAIL: says which. UNKNOWN: no app activity in the upload, or it is out of date.
"""
import json
import sys
from datetime import datetime
from datetime import datetime, timezone

LOCATION = {"location", "latitude", "longitude"}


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


def has_location(value):
    if isinstance(value, dict):
        return any(k.lower() in LOCATION or has_location(v) for k, v in value.items())
    return isinstance(value, list) and any(map(has_location, value))


def assess(approval, upload):
    screens = names(approval["screens"])
    events = upload["data"]
    states = [e[k] for e in events for k in ("ios_app_state", "android_app_state") if e.get(k)]
    bad = ["location data"] if has_location(events) else []
    for state in states:
        shown = list(state.get("window_root_view_controller_titles") or [])
        shown += [state["activity_class_name"]] if state.get("activity_class_name") else []
        if set(shown) - screens:
            bad.append("unapproved screen name")
    if bad:
        return "FAIL", bad
    return ("PASS" if states and fresh(approval, *event_times(events)) else "UNKNOWN"), []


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
# HTH Guide Excerpt: end monitor-sift-1-4-mobile-location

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


def names(value):
    """A non-empty list of distinct, non-empty strings, as a set."""
    if type(value) is not list or not value or not all(isinstance(v, str) and v for v in value):
        raise ValueError("expected a list of names")
    if len(set(value)) != len(value):
        raise ValueError("duplicate name")
    return set(value)


def event_times(events):
    return [datetime.fromtimestamp(e["time"] / 1000, timezone.utc).isoformat() for e in events]


EMPTY = None  # marks an empty object or list at the end of a path


def paths(value, prefix=()):
    """The name path of every value present, as a tuple of keys, without the values.

    Keys stay separate, so a key that contains a dot or is empty never matches a
    nested name. An empty object or list is reported too, marked with EMPTY.
    """
    if isinstance(value, (dict, list)) and not value:
        return {prefix + (EMPTY,)}
    if isinstance(value, dict):
        return set().union(*(paths(v, prefix + (k,)) for k, v in value.items()))
    if isinstance(value, list):
        return set().union(*(paths(v, prefix) for v in value))
    return {prefix}


def split_names(dotted):
    """Approved dotted names as tuples of keys."""
    return {tuple(name.split(".")) for name in dotted}


def unnamed(found, allowed):
    """Paths nobody named. An empty object or list passes only on the way to a named field."""
    extra = set()
    for path in found - allowed:
        if path and path[-1] is EMPTY:
            where = path[:-1]
            if any(name[:len(where)] == where for name in allowed):
                continue
        extra.add(path)
    return extra


def shown(path):
    """A path for the report. A key that is empty or holds a dot is quoted."""
    return ".".join("(empty)" if k is EMPTY else json.dumps(k) if not k or "." in k else k for k in path)


def assess(approval, upload, now):
    allowed, events = split_names(names(approval["fields"])), upload["data"]
    if type(events) is not list:
        raise TypeError("data is not a list")
    extra = unnamed(paths(events), allowed)
    if extra:
        return "FAIL", ["unnamed field: " + shown(path) for path in extra]
    return ("PASS" if events and fresh(approval, now, *event_times(events)) else "UNKNOWN"), []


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
# HTH Guide Excerpt: end monitor-sift-1-5-mobile-unnamed-fields

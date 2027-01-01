#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: sift-1.3
#   guide: https://howtoharden.com/guides/sift/#sift/tm-1-3/monitor-sift-1-3-unnamed-fields
#   profile: L3
#   mode: read-only
#   requires: Python 3.11+, an approval file and a capture
# Source (reviewed 2027-01-01): https://developers.sift.com/docs/curl/javascript-api/overview
# HTH Guide Excerpt: begin monitor-sift-1-3-unnamed-fields
"""Check that web requests to Sift carry only the fields you named.

Usage: check.py approval.json < capture.har
approval: {"review_at", "max_age_hours", "fields": ["bk", "tm", ...]}
Record the HAR at a proxy. Browser developer tools also list the request the
service worker stopped, so they show a failure that never left the browser.
PASS: only the script download and named fields were seen.
FAIL: lists each unnamed field, or a request of a kind nobody approved.
UNKNOWN: no page view was captured, or the capture is out of date.
"""
import json
import sys
from datetime import datetime
from urllib.parse import parse_qsl, urlsplit

SIFT_HOSTS = ("sift.com", "siftscience.com", "hexagon-analytics.com")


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


def sift_requests(har):
    """Entries in a HAR file that went to any Sift host."""
    found = []
    for entry in har["log"]["entries"]:
        host = urlsplit(entry["request"]["url"]).hostname or ""
        if any(host == h or host.endswith("." + h) for h in SIFT_HOSTS):
            found.append(entry)
    return found


def assess(approval, har):
    allowed = names(approval["fields"])
    requests = sift_requests(har)
    bad, views = [], 0
    for entry in requests:
        request, url = entry["request"], urlsplit(entry["request"]["url"])
        if request["method"] == "GET" and url.hostname == "cdn.sift.com" and not url.query:
            continue
        if request["method"] != "GET" or not url.path.endswith(".gif"):
            bad.append("unexpected request: " + request["method"] + " to " + url.hostname)
            continue
        views += 1
        sent = {name for name, _ in parse_qsl(url.query, keep_blank_values=True)}
        bad += ["unnamed field: " + name for name in sent - allowed]
    if bad:
        return "FAIL", bad
    current = views and fresh(approval, *[e["startedDateTime"] for e in requests])
    return ("PASS" if current else "UNKNOWN"), []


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
# HTH Guide Excerpt: end monitor-sift-1-3-unnamed-fields

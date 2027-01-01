#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: sift-1.2
#   guide: https://howtoharden.com/guides/sift/#sift/tm-1-2/monitor-sift-1-2-page-text
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, an approval file and a capture
# Source (reviewed 2027-01-01): https://developers.sift.com/docs/curl/javascript-api/overview
# HTH Guide Excerpt: begin monitor-sift-1-2-page-text
"""Check that the title, address and referrer sent to Sift hold only approved text.

Usage: check.py approval.json < capture.har
approval: {"review_at", "max_age_hours", "titles": [...], "paths": [...]}
Record the HAR at a proxy, as control 5.1 explains. Reads the three text fields of
Sift's page-view request: t (title), u (page address) and rf (referrer).
PASS: each is absent or approved. FAIL: names the field, never its value.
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


def clean_address(value, paths):
    """An approved path, every query value blank, and no #fragment."""
    url = urlsplit(value)
    blank = all(v == "" for _, v in parse_qsl(url.query, keep_blank_values=True))
    return url.path in paths and blank and not url.fragment


def assess(approval, har):
    titles, paths = names(approval["titles"]), names(approval["paths"])
    views = [e for e in sift_requests(har) if urlsplit(e["request"]["url"]).path.endswith(".gif")]
    if not views or not fresh(approval, *[e["startedDateTime"] for e in views]):
        return "UNKNOWN", []
    bad = []
    for entry in views:
        sent = dict(parse_qsl(urlsplit(entry["request"]["url"]).query, keep_blank_values=True))
        if sent.get("t", "") and sent["t"] not in titles:
            bad.append("t (page title)")
        if sent.get("u", "") and not clean_address(sent["u"], paths):
            bad.append("u (page address)")
        # Sift records the referrer too: only a bare origin is clean.
        if sent.get("rf", "") and not clean_address(sent["rf"], {"", "/"}):
            bad.append("rf (referrer)")
    return ("FAIL", bad) if bad else ("PASS", [])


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
# HTH Guide Excerpt: end monitor-sift-1-2-page-text

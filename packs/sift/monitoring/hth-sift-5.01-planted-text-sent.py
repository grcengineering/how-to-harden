#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: sift-5.1
#   guide: https://howtoharden.com/guides/sift/#sift/tm-5-1/monitor-sift-5-1-planted-text-sent
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, an approval file and a capture
# Source (reviewed 2027-01-01): https://developers.sift.com/docs/curl/javascript-api/overview
# HTH Guide Excerpt: begin monitor-sift-5-1-planted-text-sent
"""Look for planted test text in everything a page sends to Sift.

Usage: check.py approval.json < capture.har
approval: {"review_at", "max_age_hours", "planted": ["hth-title-7f3a", ...]}
Plant unique text in a test account's page titles, addresses, links and form
fields, visit the pages that load Sift, and record a HAR at a proxy.
Searches addresses, headers and bodies, whatever the field is called, so it also
catches a new field that a name-based check does not know yet.
PASS: every planted text was on the pages and none went to Sift.
FAIL: says where it was found. UNKNOWN: Sift was not contacted, or a planted
text never appeared on your own pages, so the test proves nothing.
Text that a script hashes or encodes in another way is not found.
"""
import json
import sys
from datetime import datetime
from urllib.parse import unquote_plus, urlsplit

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


def variants(text):
    """The text as sent, and with up to two rounds of percent-encoding removed."""
    once = unquote_plus(text)
    return (text + "\n" + once + "\n" + unquote_plus(once)).lower()


def assess(approval, har):
    planted = {p.lower() for p in names(approval["planted"])}
    if any(len(p) < 8 for p in planted):
        return "UNKNOWN", []
    to_sift = sift_requests(har)
    own, bad = "", []
    for entry in har["log"]["entries"]:
        request = entry["request"]
        if entry not in to_sift:
            own += variants(request["url"]) + (entry["response"]["content"].get("text") or "").lower()
            continue
        parts = {
            "address": request["url"],
            "header": "\n".join(h["value"] for h in request["headers"]),
            "body": (request.get("postData") or {}).get("text") or "",
        }
        for part, text in parts.items():
            if any(p in variants(text) for p in planted):
                bad.append("planted text in a Sift request " + part)
    if bad:
        return "FAIL", bad
    tested = to_sift and all(p in own for p in planted)
    current = tested and fresh(approval, *[e["startedDateTime"] for e in to_sift])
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
# HTH Guide Excerpt: end monitor-sift-5-1-planted-text-sent

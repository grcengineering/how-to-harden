#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: sift-3.1
#   guide: https://howtoharden.com/guides/sift/#sift/tm-3-1/monitor-sift-3-1-script-version
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, an approval file and a capture
# Source (reviewed 2027-01-01): https://developers.sift.com/docs
# HTH Guide Excerpt: begin monitor-sift-3-1-script-version
"""Check that browsers received the exact Sift script you approved.

Usage: check.py approval.json < capture.har
approval: {"review_at", "max_age_hours", "script": "https://cdn.sift.com/js/s-122.js",
           "integrity": "sha256-..."}
Record the HAR with response bodies. PASS: only that address was loaded and its
content matches the hash. FAIL: another address, the unpinned s.js, or other content.
UNKNOWN: no script or no body was captured, or the capture is out of date.
"""
import base64
import hashlib
import json
import sys
from datetime import datetime
from urllib.parse import urlsplit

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


def sift_requests(har):
    """Entries in a HAR file that went to any Sift host."""
    found = []
    for entry in har["log"]["entries"]:
        host = urlsplit(entry["request"]["url"]).hostname or ""
        if any(host == h or host.endswith("." + h) for h in SIFT_HOSTS):
            found.append(entry)
    return found


def body_bytes(entry):
    content = entry["response"]["content"]
    if content.get("encoding") == "base64":
        return base64.b64decode(content["text"], validate=True)
    return content["text"].encode("utf-8")


def assess(approval, har):
    expected, pinned = approval["script"], approval["integrity"]
    if not pinned.startswith("sha256-") or len(base64.b64decode(pinned[7:], validate=True)) != 32:
        return "UNKNOWN", []
    loads = [e for e in sift_requests(har) if urlsplit(e["request"]["url"]).path.endswith(".js")]
    bad = ["other script: " + urlsplit(e["request"]["url"]).path for e in loads if e["request"]["url"] != expected]
    if bad:
        return "FAIL", bad
    for entry in loads:
        if entry["response"]["status"] != 200 or not entry["response"]["content"].get("text"):
            return "UNKNOWN", []
        digest = base64.b64encode(hashlib.sha256(body_bytes(entry)).digest()).decode()
        if digest != pinned[7:]:
            return "FAIL", ["content differs from the pinned hash"]
    current = loads and fresh(approval, *[e["startedDateTime"] for e in loads])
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
# HTH Guide Excerpt: end monitor-sift-3-1-script-version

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
import re
import sys
import unicodedata
from datetime import datetime, timezone
from urllib.parse import unquote, urlsplit

SIFT_HOSTS = ("sift.com", "siftscience.com", "hexagon-analytics.com")
SCRIPT_HOST = "cdn.sift.com"
# Only a version-numbered address can be pinned. The unversioned s.js changes.
PINNABLE = re.compile(r"https://cdn\.sift\.com/js/s-[0-9]+\.js")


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


def browser_url(address):
    """Split an http(s) address the way a browser does: surrounding spaces and control
    characters dropped, tabs and line breaks removed, backslashes before the query read as /."""
    address = re.sub(r"[\t\n\r]", "", address.strip("".join(map(chr, range(0x21)))))
    end = min([i for i in (address.find("?"), address.find("#")) if i >= 0], default=len(address))
    return urlsplit(address[:end].replace("\\", "/") + address[end:])


def canonical_host(address):
    """The host as a browser reads it: percent-decoded, NFKC-mapped, split on any IDNA dot,
    each label IDNA-mapped (which drops soft hyphens and zero-width characters), lower case,
    with trailing dots dropped."""
    host = unicodedata.normalize("NFKC", unquote(browser_url(address).hostname or ""))
    labels = []
    for label in re.split("[.\u3002\uff0e\uff61]", host):
        try:
            labels.append(label.encode("idna").decode("ascii") if label else label)
        except UnicodeError:
            labels.append(label)
    return ".".join(labels).lower().rstrip(".")


def sift_requests(har):
    """Entries in a HAR file that went to any Sift host."""
    found = []
    for entry in har["log"]["entries"]:
        # Any spelling a browser reads as a Sift host counts; exact beacon and script checks stay strict.
        host = canonical_host(entry["request"]["url"])
        if any(host == h or host.endswith("." + h) for h in SIFT_HOSTS):
            found.append(entry)
    return found


def body_bytes(entry):
    content = entry["response"]["content"]
    if content.get("encoding") == "base64":
        return base64.b64decode(content["text"], validate=True)
    return content["text"].encode("utf-8")


def assess(approval, har, now):
    expected, pinned = approval["script"], approval["integrity"]
    if not pinned.startswith("sha256-") or len(base64.b64decode(pinned[7:], validate=True)) != 32:
        return "UNKNOWN", []
    if not PINNABLE.fullmatch(expected):
        return "UNKNOWN", ["the approval must name a numbered version, such as s-122.js"]
    # Anything from Sift's script host counts, and any .js or .mjs path on another Sift host.
    loads = [e for e in sift_requests(har) if canonical_host(e["request"]["url"]) == SCRIPT_HOST
             or browser_url(e["request"]["url"]).path.lower().split(";")[0].endswith((".js", ".mjs"))]
    bad = ["other script: " + browser_url(e["request"]["url"]).path for e in loads if e["request"]["url"] != expected]
    if bad:
        return "FAIL", bad
    for entry in loads:
        if entry["response"]["status"] != 200 or not entry["response"]["content"].get("text"):
            return "UNKNOWN", []
        digest = base64.b64encode(hashlib.sha256(body_bytes(entry)).digest()).decode()
        if digest != pinned[7:]:
            return "FAIL", ["content differs from the pinned hash"]
    current = loads and fresh(approval, now, *[e["startedDateTime"] for e in loads])
    return ("PASS" if current else "UNKNOWN"), []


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
# HTH Guide Excerpt: end monitor-sift-3-1-script-version

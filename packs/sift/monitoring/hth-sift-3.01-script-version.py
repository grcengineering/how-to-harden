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


# A browser records a web address in one form only: a lower-case ASCII host name, no
# login, nothing but printable ASCII, no backslash before the query and no #fragment
# (fragments are never sent). A web address in any other form cannot be read with
# certainty, so it is treated as possibly going to Sift.
RECORDED = re.compile(r"(?:https?|wss?)://(?:[a-z0-9-]+(?:\.[a-z0-9-]+)*|\[[0-9a-f:.]+\])(?::[0-9]{1,5})?"
                      r"(?:/[!\"$-/0->@-\[\]-~]*)?(?:\?[!\"$-~]*)?", re.ASCII)
WEB = re.compile(r"(?:https?|wss?):", re.IGNORECASE)


def recorded(address):
    """False for a web address (after dropping spaces and controls, as browsers do) in a form no browser records."""
    return not WEB.match(re.sub(r"[\x00-\x20\x7f]", "", address)) or bool(RECORDED.fullmatch(address))


def sift_requests(har):
    """Entries that went to any Sift host, or whose web address no browser would record."""
    found = []
    for entry in har["log"]["entries"]:
        address = entry["request"]["url"]
        host = urlsplit(address).hostname or ""
        if not recorded(address) or any(host == h or host.endswith("." + h) for h in SIFT_HOSTS):
            found.append(entry)
    return found


def body_bytes(entry):
    content = entry["response"]["content"]
    if content.get("encoding") == "base64":
        return base64.b64decode(content["text"], validate=True)
    return content["text"].encode("utf-8")


def is_script(entry):
    """A request that may have loaded code: anything from Sift's script host, any address no
    browser records, a JavaScript reply, or a .js or .mjs path (decoded, any case, without ;params)."""
    address = entry["request"]["url"]
    path = unquote(urlsplit(address).path).lower().split(";")[0]
    kind = (entry.get("response", {}).get("content", {}).get("mimeType") or "").lower()
    return ((urlsplit(address).hostname or "") == SCRIPT_HOST or not recorded(address)
            or "javascript" in kind or "ecmascript" in kind or path.endswith((".js", ".mjs")))


def assess(approval, har, now):
    expected, pinned = approval["script"], approval["integrity"]
    if not pinned.startswith("sha256-") or len(base64.b64decode(pinned[7:], validate=True)) != 32:
        return "UNKNOWN", []
    if not PINNABLE.fullmatch(expected):
        return "UNKNOWN", ["the approval must name a numbered version, such as s-122.js"]
    loads = [e for e in sift_requests(har) if is_script(e)]
    bad = ["other script: " + urlsplit(e["request"]["url"]).path for e in loads if e["request"]["url"] != expected]
    if bad:
        return "FAIL", bad
    # Every readable copy is checked before an unreadable one can make the verdict UNKNOWN.
    readable = [e for e in loads if e["response"]["status"] == 200 and e["response"]["content"].get("text")]
    for entry in readable:
        digest = base64.b64encode(hashlib.sha256(body_bytes(entry)).digest()).decode()
        if digest != pinned[7:]:
            return "FAIL", ["content differs from the pinned hash"]
    if len(readable) != len(loads):
        return "UNKNOWN", []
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

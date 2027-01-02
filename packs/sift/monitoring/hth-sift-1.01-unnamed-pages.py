#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: sift-1.1
#   guide: https://howtoharden.com/guides/sift/#sift/tm-1-1/monitor-sift-1-1-unnamed-pages
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, an approval file and a capture
# Source (reviewed 2027-01-01): https://developers.sift.com/docs/curl/javascript-api/overview
# HTH Guide Excerpt: begin monitor-sift-1-1-unnamed-pages
"""Check that pages you did not name never contact Sift.

Usage: check.py approval.json < capture.json
approval: {"review_at", "max_age_hours", "pages_without_sift": ["/", "/chat", ...]}
capture:  {"pages": [{"path": "/chat", "har": {...}}, ...]}, one fresh visit per page.
PASS: every listed page was visited and none contacted a Sift host.
FAIL: lists the pages that did. UNKNOWN: a page is missing, empty or out of date.
"""
import json
import re
import sys
from datetime import datetime, timezone
from urllib.parse import urlsplit

SIFT_HOSTS = ("sift.com", "siftscience.com", "hexagon-analytics.com")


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


def assess(approval, capture, now):
    wanted = names(approval["pages_without_sift"])
    seen, times, bad = set(), [], []
    for page in capture["pages"]:
        path, entries = page["path"], page["har"]["log"]["entries"]
        # The visit itself must be in the capture, or silence proves nothing.
        if not any(urlsplit(e["request"]["url"]).path == path for e in entries):
            return "UNKNOWN", []
        seen.add(path)
        times += [e["startedDateTime"] for e in entries]
        if path in wanted and sift_requests(page["har"]):
            bad.append(path)
    if bad:
        return "FAIL", bad
    return ("PASS" if wanted <= seen and fresh(approval, now, *times) else "UNKNOWN"), []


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
# HTH Guide Excerpt: end monitor-sift-1-1-unnamed-pages

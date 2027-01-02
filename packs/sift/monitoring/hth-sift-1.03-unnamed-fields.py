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
PASS: only a pinned script download (https://cdn.sift.com/js/s-<n>.js) and named
fields were seen, and every beacon went to hexagon-analytics.com/images/<random>.gif.
FAIL: lists each unnamed field, or a request of a kind nobody approved, including
a beacon to another Sift address.
UNKNOWN: no page view was captured, or the capture is out of date.
"""
import json
import re
import sys
from datetime import datetime, timezone
from urllib.parse import urlsplit

SIFT_HOSTS = ("sift.com", "siftscience.com", "hexagon-analytics.com")
# The beacon as the service worker passes it: this host and /images/<random>.gif,
# where the random name is letters and digits only, so it cannot carry page text.
BEACON_HOST = "hexagon-analytics.com"
BEACON_PATH = re.compile(r"/images/[A-Za-z0-9]{1,64}\.gif")
# The only other request allowed: a GET of a pinned script version, as in 3.1.
PINNED_SCRIPT = re.compile(r"https://cdn\.sift\.com/js/s-[0-9]+\.js")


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


# A browser records a web address in one form only: an http(s) or ws(s) scheme in lower
# case, a lower-case ASCII host name, no login, nothing but printable ASCII, no backslash
# before the query and no #fragment (fragments are never sent). Any other entry (no
# scheme, scheme-relative, or any other spelling) cannot be read with certainty, so it
# fails on its own and is never parsed.
RECORDED = re.compile(r"(?:https?|wss?)://(?:[a-z0-9-]+(?:\.[a-z0-9-]+)*|\[[0-9a-f:.]+\])(?::[0-9]{1,5})?"
                      r"(?:/[!\"$-/0->@-\[\]-~]*)?(?:\?[!\"$-~]*)?", re.ASCII)
SCHEME = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*):")
WEB_SCHEMES = ("http", "https", "ws", "wss")


def recorded(address):
    """True for an address a browser records: a non-web scheme such as data:, or a web
    address in the one form above that Python also parses (port in range, valid IPv6)."""
    squeezed = re.sub(r"[\x00-\x20\x7f]", "", address)
    scheme = SCHEME.match(squeezed)
    if not scheme:
        return False
    if scheme.group(1).lower() not in WEB_SCHEMES:
        return True
    if not RECORDED.fullmatch(address):
        return False
    try:
        urlsplit(address).port
    except ValueError:
        return False
    return True


def unrecorded(har):
    """Entries whose address no browser would record."""
    return [e for e in har["log"]["entries"] if not recorded(e["request"]["url"])]


def sift_requests(har):
    """Recorded entries that went to any Sift host."""
    found = []
    for entry in har["log"]["entries"]:
        address = entry["request"]["url"]
        if RECORDED.fullmatch(address) and recorded(address):
            host = urlsplit(address).hostname or ""
            if any(host == h or host.endswith("." + h) for h in SIFT_HOSTS):
                found.append(entry)
    return found


def assess(approval, har, now):
    allowed = names(approval["fields"])
    requests = sift_requests(har)
    bad, views = (["address a browser would not record"] if unrecorded(har) else []), 0
    for entry in requests:
        request, url = entry["request"], urlsplit(entry["request"]["url"])
        if request["method"] == "GET" and PINNED_SCRIPT.fullmatch(request["url"]):
            continue
        # Exactly https://hexagon-analytics.com, as a browser records it: no other scheme, port,
        # login or spelling of the host, and no #fragment.
        if (request["method"] != "GET" or not RECORDED.fullmatch(request["url"]) or url.scheme != "https"
                or url.netloc != BEACON_HOST or not BEACON_PATH.fullmatch(url.path)):
            bad.append("unexpected request: " + request["method"] + " to " + (url.hostname or ""))
            continue
        views += 1
        # Some servers split fields on ';' as well as '&', so both separate fields here.
        # Names exactly as written: an encoded %62k is not the approved "bk".
        sent = {pair.partition("=")[0] for pair in re.split("[&;]", url.query) if pair}
        bad += ["unnamed field: " + name for name in sent - allowed]
    if bad:
        return "FAIL", bad
    current = views and fresh(approval, now, *[e["startedDateTime"] for e in requests])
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
# HTH Guide Excerpt: end monitor-sift-1-3-unnamed-fields

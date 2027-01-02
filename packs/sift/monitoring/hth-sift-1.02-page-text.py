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
approval: {"review_at", "max_age_hours", "titles": [...], "paths": [...],
           "query_names": [...]}   (query_names is optional; none are allowed without it)
Record the HAR at a proxy, as control 5.1 explains. Reads the three text fields of
Sift's page-view request: t (title), u (page address) and rf (referrer), every copy
of each. An address passes only with an approved path, approved query names, blank
query values, no #fragment and no user name or password.
PASS: each is absent or approved. FAIL: names the field, never its value.
UNKNOWN: no page view was captured, or the capture is out of date.
"""
import json
import sys
import unicodedata
from datetime import datetime, timezone
from urllib.parse import parse_qsl, unquote, urlsplit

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


def canonical_host(address):
    """The host as a browser reads it: percent-decoded, NFKC-mapped (full-width letters and
    dots), any ideographic full stop as a dot, lower case, with trailing dots dropped."""
    host = unicodedata.normalize("NFKC", unquote(urlsplit(address).hostname or ""))
    return host.replace("\u3002", ".").lower().rstrip(".")


def sift_requests(har):
    """Entries in a HAR file that went to any Sift host."""
    found = []
    for entry in har["log"]["entries"]:
        # Any spelling a browser reads as a Sift host counts; exact beacon and script checks stay strict.
        host = canonical_host(entry["request"]["url"])
        if any(host == h or host.endswith("." + h) for h in SIFT_HOSTS):
            found.append(entry)
    return found


def clean_address(value, paths, query_names):
    """An approved path, approved query names with blank values, no #fragment, no login."""
    url = urlsplit(value)
    query = parse_qsl(url.query, keep_blank_values=True)
    blank = all(v == "" and n in query_names for n, v in query)
    # A bare "?name" has no "=", so parse_qsl reads it as a name: it is checked above.
    return url.path in paths and blank and not url.fragment and not (url.username or url.password)


def optional_names(value):
    """An optional list of distinct strings, as a set."""
    if value is None:
        return set()
    if type(value) is not list or not all(isinstance(v, str) and v for v in value) or len(set(value)) != len(value):
        raise ValueError("expected a list of names")
    return set(value)


def assess(approval, har, now):
    titles, paths = names(approval["titles"]), names(approval["paths"])
    query_names = optional_names(approval.get("query_names"))
    views = [e for e in sift_requests(har) if urlsplit(e["request"]["url"]).path.endswith(".gif")]
    if not views or not fresh(approval, now, *[e["startedDateTime"] for e in views]):
        return "UNKNOWN", []
    bad = []
    for entry in views:
        # Every copy of a field counts: a repeated field must not hide an earlier one.
        # Some servers split fields on ';' as well as '&', so both separate fields here.
        query = urlsplit(entry["request"]["url"]).query.replace(";", "&")
        for name, value in parse_qsl(query, keep_blank_values=True):
            if name == "t" and value and value not in titles:
                bad.append("t (page title)")
            if name == "u" and value and not clean_address(value, paths, query_names):
                bad.append("u (page address)")
            # Sift records the referrer too: only a bare origin is clean.
            if name == "rf" and value and not clean_address(value, {"", "/"}, set()):
                bad.append("rf (referrer)")
    return ("FAIL", bad) if bad else ("PASS", [])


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
# HTH Guide Excerpt: end monitor-sift-1-2-page-text

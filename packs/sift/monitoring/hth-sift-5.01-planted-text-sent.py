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
Searches addresses, headers, bodies and form parameters, whatever the field is
called, so it also catches a new field that a name-based check does not know yet.
Bodies are also searched after JSON escapes such as \\u002d are decoded.
PASS: every planted text was on the pages and none went to Sift.
FAIL: says where it was found. UNKNOWN: Sift was not contacted, or a planted
text never appeared on your own pages, so the test proves nothing.
Text that a script hashes or encodes in another way is not found.
"""
import json
import re
import sys
import unicodedata
from datetime import datetime, timezone
from urllib.parse import unquote, unquote_plus, urlsplit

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


JSON_ESCAPE = re.compile(r"\\u([0-9a-fA-F]{4})|\\(.)")


def unescape_json(text):
    """Undo JSON string escapes such as \\u002d and \\/ without parsing the body."""
    return JSON_ESCAPE.sub(lambda m: chr(int(m.group(1), 16)) if m.group(1) else m.group(2), text)


def variants(text):
    """The text as sent, without JSON escapes, and with up to two rounds of percent-encoding removed."""
    text = text + "\n" + unescape_json(text)
    once = unquote_plus(text)
    return (text + "\n" + once + "\n" + unquote_plus(once)).lower()


def assess(approval, har, now):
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
        post = request.get("postData") or {}
        parts = {
            "address": request["url"],
            "header": "\n".join(h["value"] for h in request["headers"]),
            "body": (post.get("text") or "") + "\n" + "\n".join(
                (p.get("name") or "") + "=" + (p.get("value") or "") for p in post.get("params") or []),
        }
        for part, text in parts.items():
            if any(p in variants(text) for p in planted):
                bad.append("planted text in a Sift request " + part)
    if bad:
        return "FAIL", bad
    tested = to_sift and all(p in own for p in planted)
    current = tested and fresh(approval, now, *[e["startedDateTime"] for e in to_sift])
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
# HTH Guide Excerpt: end monitor-sift-5-1-planted-text-sent

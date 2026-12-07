#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: smartsheet-3.1
#   guide: https://howtoharden.com/guides/smartsheet/#smartsheet/tm-3-1/monitor-smartsheet-3-1-token-expiry
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent approval and a minimized local capture
# Source (reviewed 2026-12-05): https://developers.smartsheet.com/api/smartsheet/openapi/events/list-events
# HTH Guide Excerpt: begin monitor-smartsheet-3-1-token-expiry
"""Check the recorded expiry of one approved access-token authorization on a US plan.
Discard the token name, token display value, user details and other event attributes.

Pass the independent approval JSON file as the sole argument. Supply the capture
on stdin with tenant, source_url, http_status, current_for_review and response.
Use opaque IDs for scope. The capture owner confirms provenance, scope and time
before setting current_for_review to true. For source_url retain the canonical
resource URL and the scope parameters shown in the synthetic fixture. Drop
pagination and field selection after confirming what the capture covers.
Example inputs: tests/fixtures/threat-control-smartsheet.json under
monitor-smartsheet-3-1-token-expiry.
Omit credentials, headers, names and content. Output covers this observation only.
"""
import json
import re
import sys
from datetime import datetime


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result


def select_one(rows, predicate):
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("invalid records")
    matches = [row for row in rows if predicate(row)]
    if len(matches) != 1:
        raise ValueError("missing or ambiguous record")
    return matches[0]


def instant(value):
    if not isinstance(value, str):
        raise ValueError("missing timestamp")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.utcoffset() is None:
        raise ValueError("missing time zone")
    return result


def assess(approval, capture):
    tenant = approval["tenant"]
    subject = approval["subject"]
    if not all(isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_.:#@+-]{1,180}", v) for v in (tenant, subject)):
        return "UNKNOWN"
    if capture.get("current_for_review") is not True or capture.get("tenant") != tenant:
        return "UNKNOWN"
    if type(capture.get("http_status")) is not int or capture["http_status"] != 200:
        return "UNKNOWN"
    if capture.get("source_url") != "https://api.smartsheet.com/2.0/events":
        return "UNKNOWN"
    response = capture["response"]
    event = select_one(response["data"], lambda row: row["eventId"] == subject)
    if event["objectType"] != "ACCESS_TOKEN" or event["action"] != "AUTHORIZE":
        return "UNKNOWN"
    return "PASS" if instant(event["additionalDetails"]["tokenExpirationTimestamp"]) <= instant(approval["latest_expiry"]) else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected an approval file")
    with open(sys.argv[1], encoding="utf-8") as source:
        approval = json.load(source, object_pairs_hook=unique_fields)
    capture = json.load(sys.stdin, object_pairs_hook=unique_fields)
    verdict = assess(approval, capture)
except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-smartsheet-3-1-token-expiry

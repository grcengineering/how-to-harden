#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: calendly-2.1
#   guide: https://howtoharden.com/guides/calendly/#calendly/tm-2-1/monitor-calendly-2-1-activity-action
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://developer.calendly.com/api-docs/calendly-api/activity-log/list-activity-log-entries
# HTH Guide Excerpt: begin monitor-calendly-2-1-activity-action
"""Review activity action for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-calendly.json, entry monitor-calendly-2-1-activity-action.
The reviewer binds tenant, subject, canonical source and review time. Use only
the vendor fields in the fixture. Drop content, raw headers and credential values.
A verdict covers this observation at the specified review time.
"""
import json
import sys
from datetime import datetime


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate field")
    return fields


def read_json(stream):
    # Bound even malformed local input. Redacted fixtures need only small records.
    raw = stream.read(131073)
    if len(raw) > 131072:
        raise ValueError("capture too large")
    return json.loads(raw, object_pairs_hook=unique_fields)


def instant(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.utcoffset() is None:
        raise ValueError("timestamp lacks zone")
    return stamp


def assess(approval, capture):
    tenant, subject = approval["tenant"], approval["subject"]
    if not all(isinstance(v, str) and v.strip() == v and v for v in (tenant, subject)):
        return "UNKNOWN"
    if capture["tenant"] != tenant or capture["subject"] != subject:
        return "UNKNOWN"
    if type(capture["http_status"]) is not int or capture["http_status"] != 200:
        return "UNKNOWN"
    if capture["source_url"] != f'https://api.calendly.com/activity_log_entries?organization=https%3A%2F%2Fapi.calendly.com%2Forganizations%2F{tenant}':
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    response = capture["response"]
    event_uri = f"https://api.calendly.com/activity_log_entries/{subject}"
    events = [r for r in response["collection"] if r["uri"] == event_uri]
    if len(events) != 1 or events[0]["organization"] != f"https://api.calendly.com/organizations/{tenant}":
        return "UNKNOWN"
    event = events[0]
    if not 0 <= (instant(capture["captured_at"]) - instant(event["occurred_at"])).total_seconds() <= window:
        return "UNKNOWN"
    if not all(isinstance(v, str) and v.strip() for v in (event["fully_qualified_name"], approval["expected"])):
        return "UNKNOWN"
    return "PASS" if event["fully_qualified_name"] == approval["expected"] else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-calendly-2-1-activity-action

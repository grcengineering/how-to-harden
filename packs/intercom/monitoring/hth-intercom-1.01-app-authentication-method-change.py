#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: intercom-1.1
#   guide: https://howtoharden.com/guides/intercom/#intercom/tm-1-1/monitor-intercom-1-1-app-authentication-method-change
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://developers.intercom.com/docs/references/2.5/rest-api/admins/view-admin-activity-logs
# HTH Guide Excerpt: begin monitor-intercom-1-1-app-authentication-method-change
"""Review app authentication method change for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-intercom.json, entry monitor-intercom-1-1-app-authentication-method-change.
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
    start = approval["start"]
    if type(start) is not int or start <= 0:
        return "UNKNOWN"
    if capture["source_url"] != f'https://api.intercom.io/admins/activity_logs?created_at_after={start}':
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    response = capture["response"]
    rows = [r for r in response["activity_logs"] if r["id"] == subject]
    if len(rows) != 1:
        return "UNKNOWN"
    event = rows[0]
    stamp = event["created_at"]
    if type(stamp) is not int or stamp <= start or not 0 <= instant(capture["captured_at"]).timestamp() - stamp <= window:
        return "UNKNOWN"
    observed = event["activity_type"]
    if approval["expected"] != "app_authentication_method_change" or not isinstance(observed, str) or not observed.strip():
        return "UNKNOWN"
    return "PASS" if observed == approval["expected"] else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-intercom-1-1-app-authentication-method-change

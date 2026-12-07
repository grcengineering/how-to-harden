#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: freshdesk-1.2
#   guide: https://howtoharden.com/guides/freshdesk/#freshdesk/tm-1-2/monitor-freshdesk-1-2-agent-access
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://developers.freshdesk.com/api/#view_agent
# HTH Guide Excerpt: begin monitor-freshdesk-1-2-agent-access
"""Review agent access for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-freshdesk.json, entry monitor-freshdesk-1-2-agent-access.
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
    if capture["source_url"] != f'https://{tenant}.freshdesk.com/api/v2/agents/{subject}':
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    response = capture["response"]
    if type(response["id"]) is not int or str(response["id"]) != subject:
        return "UNKNOWN"
    expected = approval["expected"]
    for record in (response, expected):
        scope = record["ticket_scope"]
        if type(scope) is not int or scope not in (1, 2, 3):
            return "UNKNOWN"
        for key in ("role_ids", "group_ids"):
            ids = record[key]
            if type(ids) is not list or any(type(i) is not int or i < 1 for i in ids) or len(set(ids)) != len(ids):
                return "UNKNOWN"
        if not record["role_ids"]:
            return "UNKNOWN"
    same = all(set(response[key]) == set(expected[key]) for key in ("role_ids", "group_ids"))
    return "PASS" if same and response["ticket_scope"] == expected["ticket_scope"] else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-freshdesk-1-2-agent-access

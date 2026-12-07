#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: freshservice-4.1
#   guide: https://howtoharden.com/guides/freshservice/#freshservice/tm-4-1/monitor-freshservice-4-1-agent-audit-action
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://api.freshservice.com/#list_audit_logs
# HTH Guide Excerpt: begin monitor-freshservice-4-1-agent-audit-action
"""Review agent audit action for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-freshservice.json, entry monitor-freshservice-4-1-agent-audit-action.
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
    if capture["source_url"] != f'https://{tenant}.freshservice.com/api/v2/audit_logs':
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    response = capture["response"]
    expected = approval["expected"]
    params = capture["request_parameters"]
    if params["filters"] != {"type": ["agent"], "agent_id": int(subject), "workspace_display_id": expected["workspace_id"]} or response["next_page_token"] is not None:
        return "UNKNOWN"
    stamp = instant(expected["time"])
    if not instant(params["since"]) <= stamp <= instant(params["before"]) <= instant(capture["captured_at"]) or not 0 <= (instant(capture["captured_at"]) - stamp).total_seconds() <= window:
        return "UNKNOWN"
    rows = [row for row in response["data"] if row["what_changed"] == "Agent" and instant(row["time"]) == stamp]
    if len(rows) != 1:
        return "UNKNOWN"
    actual = rows[0]["action"]
    if any(v not in ("Created","Updated","Deleted") for v in (actual, expected["action"])):
        return "UNKNOWN"
    return "PASS" if actual == expected["action"] else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-freshservice-4-1-agent-audit-action

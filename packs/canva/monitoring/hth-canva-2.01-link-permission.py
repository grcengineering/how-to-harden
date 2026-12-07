#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: canva-2.1
#   guide: https://howtoharden.com/guides/canva/#canva/tm-2-1/monitor-canva-2-1-link-permission
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://www.canva.dev/docs/audit-logs/actions/permissions-and-settings/
# HTH Guide Excerpt: begin monitor-canva-2-1-link-permission
"""Review link permission for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-canva.json, entry monitor-canva-2-1-link-permission.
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
    if capture["artifact"] != 'Canva organization audit event' or approval["artifact"] != capture["artifact"]:
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    response = capture["response"]
    if response["id"] != subject or response["actor"]["organization"]["id"] != tenant:
        return "UNKNOWN"
    timestamp = response["timestamp"]
    if type(timestamp) is not int or not 0 <= instant(capture["captured_at"]).timestamp() - timestamp / 1000 <= window:
        return "UNKNOWN"
    if response["outcome"]["result"] != "PERMITTED":
        return "UNKNOWN"
    target, action, expected = response["target"], response["action"], approval["expected"]
    if target["type"] != "TEAM" or target["team"]["id"] != expected["team"]:
        return "UNKNOWN"
    if action["type"] != "UPDATE_TEAM_PERMISSION" or action["team_permission"] != "SHARE_DESIGNS_EXTERNALLY_VIA_LINKS":
        return "UNKNOWN"
    roles = ("NO_ONE", "TEAM_ADMINS", "TEAM_BRAND_DESIGNERS_AND_TEAM_ADMINS", "EVERYONE")
    role = action["new_team_permission_role"]
    if role not in roles or expected["role"] not in roles or not isinstance(action["new_groups"], list):
        return "UNKNOWN"
    groups = [group["id"] for group in action["new_groups"]]
    for values in (groups, expected["groups"]):
        if not isinstance(values, list) or not all(isinstance(v, str) and v.strip() for v in values) or len(set(values)) != len(values):
            return "UNKNOWN"
    return "PASS" if role == expected["role"] and set(groups) == set(expected["groups"]) else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-canva-2-1-link-permission

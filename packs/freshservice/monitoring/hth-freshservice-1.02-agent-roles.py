#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: freshservice-1.2
#   guide: https://howtoharden.com/guides/freshservice/#freshservice/tm-1-2/monitor-freshservice-1-2-agent-roles
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://api.freshservice.com/#view_an_agent
# HTH Guide Excerpt: begin monitor-freshservice-1-2-agent-roles
"""Review agent roles for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-freshservice.json, entry monitor-freshservice-1-2-agent-roles.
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
    if capture["source_url"] != f'https://{tenant}.freshservice.com/api/v2/agents/{subject}':
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    response = capture["response"]
    agent = response["agent"]
    if type(agent["id"]) is not int or str(agent["id"]) != subject:
        return "UNKNOWN"
    def assignments(rows):
        if type(rows) is not list or not rows:
            raise ValueError("missing roles")
        result = {}
        for row in rows:
            role, scope = row["role_id"], row["assignment_scope"]
            if type(role) is not int or role < 1 or role in result or scope not in ("entire_helpdesk","member_groups","specified_groups","assigned_items"):
                raise ValueError("unrecognized role assignment")
            groups = row["groups"] if scope == "specified_groups" else []
            if type(groups) is not list or (scope == "specified_groups" and not groups) or any(type(g) is not int or g < 1 for g in groups) or len(set(groups)) != len(groups):
                raise ValueError("unrecognized group assignment")
            result[role] = (scope, set(groups))
        return result
    return "PASS" if assignments(agent["roles"]) == assignments(approval["expected"]) else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-freshservice-1-2-agent-roles

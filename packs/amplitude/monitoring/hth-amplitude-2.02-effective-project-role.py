#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: amplitude-2.2
#   guide: https://howtoharden.com/guides/amplitude/#amplitude/tm-2-2/monitor-amplitude-2-2-effective-project-role
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://amplitude.com/docs/apis/user-management/effective-access/get-project-effective-access
# HTH Guide Excerpt: begin monitor-amplitude-2-2-effective-project-role
"""Review effective project role for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-amplitude.json, entry monitor-amplitude-2-2-effective-project-role.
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
    if capture["artifact"] != 'Amplitude effective project access data row' or approval["artifact"] != capture["artifact"]:
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    required = ('organization', 'project', 'member')
    scoped = approval["scope"]
    if type(scoped) is not dict or set(scoped) != set(required):
        return "UNKNOWN"
    if any(type(v) is not str or not v.strip() for v in scoped.values()):
        return "UNKNOWN"
    if capture["scope"] != scoped:
        return "UNKNOWN"
    response = capture["response"]
    expected = approval["expected"]
    rows = response["rows"]
    if type(rows) is not list:
        return "UNKNOWN"
    matches = [
        row for row in rows
        if (
            isinstance(row["principalId"], str)
            and row["principalId"] == subject
            and isinstance(row["principalType"], str)
            and row["principalType"] == expected["scope_1"]
            and type(row["appId"]) is int
            and row["appId"] == expected["scope_2"]
        )
    ]
    if len(matches) != 1:
        return "UNKNOWN"
    record = matches[0]
    observed, approved = record["role"]["uuid"], expected["value"]
    if any(type(value) is not str or not value.strip() for value in (observed, approved)):
        return "UNKNOWN"
    return "PASS" if observed == approved else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-amplitude-2-2-effective-project-role

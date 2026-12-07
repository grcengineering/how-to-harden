#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: segment-2.2
#   guide: https://howtoharden.com/guides/segment/#segment/tm-2-2/monitor-segment-2-2-explicit-resource-ids
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://raw.githubusercontent.com/segmentio/public-api-sdk-go/master/api/model_user_v1.go
# HTH Guide Excerpt: begin monitor-segment-2-2-explicit-resource-ids
"""Review explicit resource ids for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-segment.json, entry monitor-segment-2-2-explicit-resource-ids.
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
    if capture["artifact"] != 'Get user / one complete permission projection for explicit-resource-ids' or approval["artifact"] != capture["artifact"]:
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    required = ('workspace',)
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
    matches = [row for row in rows if isinstance(row["id"], str) and row["id"] == subject]
    if len(matches) != 1:
        return "UNKNOWN"
    record = matches[0]
    observed, approved = record["permissions"], expected["value"]
    if type(observed) is not list or not observed or type(approved) is not list or not approved:
        return "UNKNOWN"
    if any(type(v) is not str or not v.strip() for v in approved) or len(set(approved)) != len(approved):
        return "UNKNOWN"
    roles = [p["roleId"] for p in observed]
    if any(type(v) is not str or not v.strip() for v in roles) or len(set(roles)) != len(roles):
        return "UNKNOWN"
    selected = [p for p in observed if p["roleId"] == expected["role"]]
    if len(selected) != 1 or selected[0].get("labels") or type(selected[0]["resources"]) is not list:
        return "UNKNOWN"
    items = selected[0]["resources"]
    if not items or any(item["type"] != expected["resource_type"] or item.get("labels") for item in items):
        return "UNKNOWN"
    ids = [item["id"] for item in items]
    if any(type(v) is not str or not v.strip() for v in ids) or len(set(ids)) != len(ids):
        return "UNKNOWN"
    return "PASS" if set(ids) == set(approved) else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-segment-2-2-explicit-resource-ids

#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: bamboohr-3.1
#   guide: https://howtoharden.com/guides/bamboohr/#bamboohr/tm-3-1/monitor-bamboohr-3-1-visible-fields
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://documentation.bamboohr.com/reference/get-employee
# HTH Guide Excerpt: begin monitor-bamboohr-3-1-visible-fields
"""Review visible fields for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-bamboohr.json, entry monitor-bamboohr-3-1-visible-fields.
The reviewer binds tenant, parent, subject, source artifact and review time. Use only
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
    if capture["artifact"] != 'Get Employee / fixed-request response keys only' or approval["artifact"] != capture["artifact"]:
        return "UNKNOWN"
    parent = approval["parent"]
    if type(parent) is not str or not parent.strip() or capture["parent"] != parent:
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    response = capture["response"]
    if type(response) is not dict or set(response) != {"rows"}:
        return "UNKNOWN"
    rows = response["rows"]
    if type(rows) is not list or len(rows) != 1:
        return "UNKNOWN"
    record = rows[0]
    if type(record) is not dict or set(record) != set(('returned field names',)):
        return "UNKNOWN"
    observed = record['returned field names']
    approved = approval["expected"]
    for values in (observed, approved):
        if type(values) is not list or not values:
            return "UNKNOWN"
        if any(type(value) is not str or not value.strip() for value in values):
            return "UNKNOWN"
        if len(set(values)) != len(values):
            return "UNKNOWN"
    requested = capture["requested_fields"]
    expected_request = approval["requested_fields"]
    for fields in (requested, expected_request):
        if type(fields) is not list or not fields or any(type(v) is not str or not v.strip() for v in fields):
            return "UNKNOWN"
        if len(set(fields)) != len(fields):
            return "UNKNOWN"
    if set(requested) != set(expected_request) or not set(approved) <= set(requested):
        return "UNKNOWN"
    return "PASS" if set(observed) == set(approved) else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-bamboohr-3-1-visible-fields

#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: power-bi-2.3
#   guide: https://howtoharden.com/guides/power-bi/#power-bi/tm-2-3/monitor-power-bi-2-3-tenant-setting
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://learn.microsoft.com/en-us/rest/api/fabric/admin/tenants/list-tenant-settings
# HTH Guide Excerpt: begin monitor-power-bi-2-3-tenant-setting
"""Review tenant setting for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-power-bi.json, entry monitor-power-bi-2-3-tenant-setting.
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
    if capture["artifact"] != 'Fabric list tenant settings entry' or approval["artifact"] != capture["artifact"]:
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    response = capture["response"]
    expected = approval["expected"]
    if expected["scope_1"] != "Service principals can call Fabric public APIs":
        return "UNKNOWN"
    rows = response["rows"]
    if type(rows) is not list:
        return "UNKNOWN"
    matches = [
        row for row in rows
        if (
            isinstance(row["settingName"], str)
            and row["settingName"] == subject
            and isinstance(row["title"], str)
            and row["title"] == expected["scope_1"]
        )
    ]
    if len(matches) != 1:
        return "UNKNOWN"
    record = matches[0]
    observed, approved = record["enabled"], expected["value"]
    if any(type(value) is not bool for value in (observed, approved)):
        return "UNKNOWN"
    if observed != approved:
        return "FAIL"
    capability = record["canSpecifySecurityGroups"]
    if type(capability) is not bool or type(expected["canSpecifySecurityGroups"]) is not bool:
        return "UNKNOWN"
    if capability != expected["canSpecifySecurityGroups"]:
        return "UNKNOWN"
    if observed and capability:
        for field in ("enabledSecurityGroups", "excludedSecurityGroups"):
            groups = record[field]
            wanted = expected[field]
            if type(groups) is not list or type(wanted) is not list:
                return "UNKNOWN"
            actual = [g["graphId"] for g in groups]
            if any(type(g) is not str or not g.strip() for g in actual + wanted) or len(set(actual)) != len(actual) or len(set(wanted)) != len(wanted):
                return "UNKNOWN"
            if set(actual) != set(wanted):
                return "FAIL"
    return "PASS"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-power-bi-2-3-tenant-setting

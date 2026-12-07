#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: databricks-3.1
#   guide: https://howtoharden.com/guides/databricks/#databricks/tm-3-1/monitor-databricks-3-1-policy-runtime
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://raw.githubusercontent.com/databricks/databricks-sdk-py/main/databricks/sdk/service/compute.py
# HTH Guide Excerpt: begin monitor-databricks-3-1-policy-runtime
"""Review policy runtime for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-databricks.json, entry monitor-databricks-3-1-policy-runtime.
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
    if capture["artifact"] != 'Get compute policy / captured definition JSON' or approval["artifact"] != capture["artifact"]:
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
    matches = [row for row in rows if isinstance(row["policy_id"], str) and row["policy_id"] == subject]
    if len(matches) != 1:
        return "UNKNOWN"
    record = matches[0]
    observed, approved = record["definition"], expected["value"]
    if any(type(value) is not str or not value.strip() for value in (observed, approved)):
        return "UNKNOWN"
    rule = json.loads(observed, object_pairs_hook=unique_fields)["spark_version"]
    if rule["type"] != "fixed" or type(rule["value"]) is not str or not rule["value"].strip():
        return "UNKNOWN"
    return "PASS" if rule["value"] == approved else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-databricks-3-1-policy-runtime

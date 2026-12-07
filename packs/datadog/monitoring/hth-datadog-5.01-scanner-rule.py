#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: datadog-5.1
#   guide: https://howtoharden.com/guides/datadog/#datadog/tm-5-1/monitor-datadog-5-1-scanner-rule
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://docs.datadoghq.com/api/latest/sensitive-data-scanner/list-scanning-groups.md
# HTH Guide Excerpt: begin monitor-datadog-5-1-scanner-rule
"""Review scanner rule for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-datadog.json, entry monitor-datadog-5-1-scanner-rule.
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
    if capture["source_url"] != 'https://api.datadoghq.com/api/v2/sensitive-data-scanner/config':
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    response = capture["response"]
    rows = [row for row in response["included"] if row["type"] == "sensitive_data_scanner_rule" and row["id"] == subject]
    if len(rows) != 1:
        return "UNKNOWN"
    attr, expected = rows[0]["attributes"], approval["expected"]
    enabled, action = attr["is_enabled"], attr["text_replacement"]["type"]
    actions = ("none","hash","replacement_string","partial_replacement_from_beginning","partial_replacement_from_end")
    if type(enabled) is not bool or type(expected["enabled"]) is not bool or action not in actions or expected["action"] not in actions:
        return "UNKNOWN"
    return "PASS" if enabled == expected["enabled"] and action == expected["action"] else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-datadog-5-1-scanner-rule

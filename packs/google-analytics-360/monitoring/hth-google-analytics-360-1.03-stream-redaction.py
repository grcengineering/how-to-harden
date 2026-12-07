#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: google-analytics-360-1.3
#   guide: https://howtoharden.com/guides/google-analytics-360/#google-analytics-360/tm-1-3/monitor-google-analytics-360-1-3-stream-redaction
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://developers.google.com/analytics/devguides/config/admin/v1/rest/v1alpha/DataRedactionSettings
# HTH Guide Excerpt: begin monitor-google-analytics-360-1-3-stream-redaction
"""Compare Admin API web stream DataRedactionSettings with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-google-analytics-360.json, entry monitor-google-analytics-360-1-3-stream-redaction.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
A verdict covers this observation at the specified review time.
"""
import json
import sys
import re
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
    scope = ('tenant', 'parent', 'subject', 'case', 'custodian')
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'http_status')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'Admin API web stream DataRedactionSettings' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('emailRedactionEnabled', 'queryParameterRedactionEnabled', 'queryParameterKeys')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    if type(capture["http_status"]) is not int or capture["http_status"] != 200:
        return "UNKNOWN"
    for value in (observed['emailRedactionEnabled'], expected['emailRedactionEnabled']):
        if not (type(value) is bool):
            return "UNKNOWN"
    for value in (observed['queryParameterRedactionEnabled'], expected['queryParameterRedactionEnabled']):
        if not (type(value) is bool):
            return "UNKNOWN"
    for value in (observed['queryParameterKeys'], expected['queryParameterKeys']):
        if not (isinstance(value, list) and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]{0,63}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['queryParameterKeys'] = set(observed['queryParameterKeys'])
    expected['queryParameterKeys'] = set(expected['queryParameterKeys'])
    return "PASS" if observed == expected else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-google-analytics-360-1-3-stream-redaction

#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: idrive-1.3
#   guide: https://howtoharden.com/guides/idrive/#idrive/tm-1-3/monitor-idrive-1-3-device-set
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-07): https://help.idrive.com/dashboard-faq-6series
# HTH Guide Excerpt: begin monitor-idrive-1-3-device-set
"""Compare the complete set of device aliases represented in an existing Backup Activity Report for the approved reporting interval with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-idrive.json, entry monitor-idrive-1-3-device-set.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the complete set of device aliases represented in an existing Backup
Activity Report for the approved reporting interval, retain only device_set.
Replace identities and resource identifiers with case-local aliases.

Evidence limit: An unidentified report interval, partial export or unreconciled
inventory cannot establish coverage.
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
    if type(approval) is not dict or set(approval) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'review_at', 'max_age_seconds', 'expected', 'period_from', 'period_until')):
        return "UNKNOWN"
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'period_from', 'period_until', 'report', 'device_inventory_independent')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'The complete set of device aliases represented in an existing Backup Activity Report for the approved reporting interval' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('device_set',)
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['device_set'], expected['device_set']):
        if not (isinstance(value, list) and len(value) <= 256 and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['device_set'] = set(observed['device_set'])
    expected['device_set'] = set(expected['device_set'])
    start, end = instant(approval['period_from']), instant(approval['period_until'])
    if not start < end <= instant(capture['captured_at']):
        return "UNKNOWN"
    if (instant(capture['period_from']), instant(capture['period_until'])) != (start, end):
        return "UNKNOWN"
    if not expected['device_set']:
        return "UNKNOWN"
    if type(capture['report']) is not str or capture['report'] != 'Backup Activity':
        return "UNKNOWN"
    if type(capture['device_inventory_independent']) is not bool or capture['device_inventory_independent'] != True:
        return "UNKNOWN"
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
# HTH Guide Excerpt: end monitor-idrive-1-3-device-set

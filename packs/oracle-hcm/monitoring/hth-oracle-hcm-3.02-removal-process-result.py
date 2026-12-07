#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: oracle-hcm-3.2
#   guide: https://howtoharden.com/guides/oracle-hcm/#oracle-hcm/tm-3-2/monitor-oracle-hcm-3-2-removal-process-result
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://docs.oracle.com/en/cloud/saas/human-resources/fahdl/removing-person-information-explained.html
# HTH Guide Excerpt: begin monitor-oracle-hcm-3-2-removal-process-result
"""Compare Oracle HCM Remove Person Information completed process summary with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-oracle-hcm.json, entry monitor-oracle-hcm-3-2-removal-process-result.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
Review the approved template and eligible scope after holds are cleared. From an
existing completed process retain its mode, status and documented submission
time with a known offset. The case binds the same process and intended
population by alias.

Evidence limit: Missing or nonterminal process, ambiguous scope, unknown holds
or unsupported mode leave disposal unknown. Success alone cannot prove every
eligible object was removed.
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
    scope = ('tenant', 'parent', 'subject', 'case', 'custodian')
    if type(approval) is not dict or set(approval) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'review_at', 'max_age_seconds', 'expected', 'period_start', 'due_at')):
        return "UNKNOWN"
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'submitted_at')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'Oracle HCM Remove Person Information completed process summary' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('mode', 'status')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['mode'], expected['mode']):
        if not (type(value) is str and value in ('Remove', 'Report')):
            return "UNKNOWN"
    for value in (observed['status'], expected['status']):
        if not (type(value) is str and value in ('Success', 'Error')):
            return "UNKNOWN"
    start, due = instant(approval["period_start"]), instant(approval["due_at"])
    submitted = instant(capture["submitted_at"])
    if not start < due <= instant(capture["captured_at"]) or not start <= submitted <= instant(capture["captured_at"]):
        return "UNKNOWN"
    if (instant(approval["review_at"]) - start).total_seconds() > window or expected != {"mode": "Remove", "status": "Success"}:
        return "UNKNOWN"
    if submitted > due:
        return "FAIL"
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
# HTH Guide Excerpt: end monitor-oracle-hcm-3-2-removal-process-result

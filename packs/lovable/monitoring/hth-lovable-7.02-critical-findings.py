#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: lovable-7.2
#   guide: https://howtoharden.com/guides/lovable/#lovable/tm-7-2/monitor-lovable-7-2-critical-findings
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-07): https://docs.lovable.dev/features/security-center
# HTH Guide Excerpt: begin monitor-lovable-7-2-critical-findings
"""Compare the critical error count for one fully scanned project row in a complete Security Center Code analysis projects export with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-lovable.json, entry monitor-lovable-7-2-critical-findings.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the critical error count for one fully scanned project row in a complete
Security Center Code analysis projects export, retain only critical_findings.
Replace identities and resource identifiers with case-local aliases.

Evidence limit: A clean dashboard without complete project and scan coverage
cannot establish posture.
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
    if type(approval) is not dict or set(approval) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'review_at', 'max_age_seconds', 'expected')):
        return "UNKNOWN"
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'last_scan_at', 'view', 'scan_completed')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'The critical error count for one fully scanned project row in a complete Security Center Code analysis projects export' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('critical_findings',)
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['critical_findings'], expected['critical_findings']):
        if not (type(value) is int and 0 <= value <= 100000):
            return "UNKNOWN"
    scan = instant(capture["last_scan_at"])
    if scan > instant(capture["captured_at"]) or (instant(approval["review_at"]) - scan).total_seconds() > window:
        return "UNKNOWN"
    if type(capture['view']) is not str or capture['view'] != 'code-analysis-project-export':
        return "UNKNOWN"
    if type(capture['scan_completed']) is not bool or capture['scan_completed'] != True:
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
# HTH Guide Excerpt: end monitor-lovable-7-2-critical-findings

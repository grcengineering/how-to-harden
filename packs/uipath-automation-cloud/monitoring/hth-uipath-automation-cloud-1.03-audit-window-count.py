#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: uipath-automation-cloud-1.3
#   guide: https://howtoharden.com/guides/uipath-automation-cloud/#uipath-automation-cloud/tm-1-3/monitor-uipath-automation-cloud-1-3-audit-window-count
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-07): https://docs.uipath.com/automation-cloud/automation-cloud/latest/api-guide/audit-logs
# HTH Guide Excerpt: begin monitor-uipath-automation-cloud-1-3-audit-window-count
"""Compare the complete count for one onboarded source and event type in an authorized closed organization-audit window with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-uipath-automation-cloud.json, entry monitor-uipath-automation-cloud-1-3-audit-window-count.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the complete count for one onboarded source and event type in an authorized
closed organization-audit window, retain only count. Replace identities and
resource identifiers with case-local aliases.

Evidence limit: A capped sample or a non-onboarded service cannot support a
complete count.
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
    if type(approval) is not dict or set(approval) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'review_at', 'max_age_seconds', 'expected', 'window_start', 'window_end')):
        return "UNKNOWN"
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'window_start', 'window_end', 'truncated', 'deduplicated', 'audit_experience', 'source_onboarded', 'terminal_page')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'The complete count for one onboarded source and event type in an authorized closed organization-audit window' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('count',)
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['count'], expected['count']):
        if not (type(value) is int and 0 <= value <= 100000):
            return "UNKNOWN"
    start, end = instant(approval["window_start"]), instant(approval["window_end"])
    if not (start < end <= instant(capture["captured_at"])) or (instant(approval["review_at"]) - start).total_seconds() > window:
        return "UNKNOWN"
    if (instant(capture["window_start"]), instant(capture["window_end"])) != (start, end) or expected["count"] <= 0:
        return "UNKNOWN"
    if type(capture['truncated']) is not bool or capture['truncated'] != False:
        return "UNKNOWN"
    if type(capture['deduplicated']) is not bool or capture['deduplicated'] != True:
        return "UNKNOWN"
    if type(capture['audit_experience']) is not str or capture['audit_experience'] != 'unified':
        return "UNKNOWN"
    if type(capture['source_onboarded']) is not bool or capture['source_onboarded'] != True:
        return "UNKNOWN"
    if type(capture['terminal_page']) is not bool or capture['terminal_page'] != True:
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
# HTH Guide Excerpt: end monitor-uipath-automation-cloud-1-3-audit-window-count

#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: ziphq-1.4
#   guide: https://howtoharden.com/guides/ziphq/#ziphq/tm-1-4/monitor-ziphq-1-4-provisioning-scope
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-07): https://learn.microsoft.com/en-us/entra/identity/saas-apps/zip-provisioning-tutorial
# HTH Guide Excerpt: begin monitor-ziphq-1-4-provisioning-scope
"""Compare the Entra provisioning scope on the selected Zip provisioning application with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-ziphq.json, entry monitor-ziphq-1-4-provisioning-scope.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the Entra provisioning scope on the selected Zip provisioning application,
retain only provisioning_scope. Replace identities and resource identifiers with
case-local aliases.

Evidence limit: A configured scope does not attest job completion or native
session revocation.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'provider', 'target_app', 'provisioning_job_resolved')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'The Entra provisioning scope on the selected Zip provisioning application' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('provisioning_scope',)
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['provisioning_scope'], expected['provisioning_scope']):
        if not (type(value) is str and value in ('assigned', 'all')):
            return "UNKNOWN"
    if type(capture['provider']) is not str or capture['provider'] != 'Entra':
        return "UNKNOWN"
    if type(capture['target_app']) is not str or capture['target_app'] != 'Zip':
        return "UNKNOWN"
    if type(capture['provisioning_job_resolved']) is not bool or capture['provisioning_job_resolved'] != True:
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
# HTH Guide Excerpt: end monitor-ziphq-1-4-provisioning-scope

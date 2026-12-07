#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: guidewire-cloud-1.3
#   guide: https://howtoharden.com/guides/guidewire-cloud/#guidewire-cloud/tm-1-3/monitor-guidewire-cloud-1-3-repository-thresholds
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://docs.guidewire.com/cloud/console/repositorysettingsapi/guide-merge-checks/
# HTH Guide Excerpt: begin monitor-guidewire-cloud-1-3-repository-thresholds
"""Compare Admin API Guidewire effective repository minimum approvals and successful builds with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-guidewire-cloud.json, entry monitor-guidewire-cloud-1-3-repository-thresholds.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
For the approved repository and star system, retain origins and effective
thresholds for minimum approvals and successful builds. Encode disabled as zero
only when explicitly disabled; absent or unresolved records are unknown.

Evidence limit: Unresolved inheritance, unsupported repositories, missing keys
or branch permissions leave enforcement unknown.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'http_status')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'Admin API Guidewire effective repository minimum approvals and successful builds' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('approvals', 'builds', 'approval_origin', 'build_origin')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    if type(capture["http_status"]) is not int or capture["http_status"] != 200:
        return "UNKNOWN"
    for value in (observed['approvals'], expected['approvals']):
        if not (type(value) is int and 0 <= value <= 9999):
            return "UNKNOWN"
    for value in (observed['builds'], expected['builds']):
        if not (type(value) is int and 0 <= value <= 9999):
            return "UNKNOWN"
    for value in (observed['approval_origin'], expected['approval_origin']):
        if not (type(value) is str and value in ('PROJECT', 'REPOSITORY')):
            return "UNKNOWN"
    for value in (observed['build_origin'], expected['build_origin']):
        if not (type(value) is str and value in ('PROJECT', 'REPOSITORY')):
            return "UNKNOWN"
    if expected["approvals"] < 1 or expected["builds"] < 1:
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
# HTH Guide Excerpt: end monitor-guidewire-cloud-1-3-repository-thresholds

#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: kernel-1.1
#   guide: https://howtoharden.com/guides/kernel/#kernel/tm-1-1/monitor-kernel-1-1-key-scope-project-alias
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-07): https://www.kernel.sh/docs/info/api-keys
# HTH Guide Excerpt: begin monitor-kernel-1-1-key-scope-project-alias
"""Check whether a Kernel API key has its independently approved project binding.

Read the approved baseline JSON from the sole file argument and the redacted
observation from stdin. See tests/fixtures/threat-control-kernel.json.
The custodian projects a confirmed project ID to a single local alias in
project_binding. Use an empty list only for a confirmed organization-wide key.
Set binding_resolved to false when scope is unavailable or ambiguous. Never
retain key text. This check does not inspect permissions within the project.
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
    if type(approval) is not dict or set(approval) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'review_at', 'max_age_seconds', 'expected')):
        return "UNKNOWN"
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'resource', 'binding_resolved')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'Kernel API key project binding metadata for one organization credential inventory record' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    for record in (observed, expected):
        if type(record) is not dict or set(record) != {"project_binding"}:
            return "UNKNOWN"
        binding = record["project_binding"]
        if type(binding) is not list or len(binding) > 1:
            return "UNKNOWN"
        if binding and (type(binding[0]) is not str or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", binding[0])):
            return "UNKNOWN"
    if not expected["project_binding"]:
        return "UNKNOWN"
    if type(capture['resource']) is not str or capture['resource'] != 'API-key':
        return "UNKNOWN"
    if type(capture['binding_resolved']) is not bool or capture['binding_resolved'] != True:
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
# HTH Guide Excerpt: end monitor-kernel-1-1-key-scope-project-alias

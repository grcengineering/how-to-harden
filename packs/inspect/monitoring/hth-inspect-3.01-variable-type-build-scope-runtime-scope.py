#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: inspect-3.1
#   guide: https://howtoharden.com/guides/inspect/#inspect/tm-3-1/monitor-inspect-3-1-variable-type-build-scope-runtime-scope
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-07): https://docs.inspect.com/settings/repositories/environment-variables
# HTH Guide Excerpt: begin monitor-inspect-3-1-variable-type-build-scope-runtime-scope
"""Compare the saved type and Build and Runtime scope of a single repository-resolved variable, omitting name and value with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-inspect.json, entry monitor-inspect-3-1-variable-type-build-scope-runtime-scope.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the saved type and Build and Runtime scope of a single repository-resolved
variable, omitting name and value, retain only variable_type, build_scope,
runtime_scope. Replace identities and resource identifiers with case-local
aliases.

Evidence limit: Unsaved drafts, unresolved overrides or an unidentified
lifecycle yield unknown.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'saved', 'repository_override_resolved')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'The saved type and Build and Runtime scope of a single repository-resolved variable, omitting name and value' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('variable_type', 'build_scope', 'runtime_scope')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['variable_type'], expected['variable_type']):
        if not (type(value) is str and value in ('Secret', 'Plain text')):
            return "UNKNOWN"
    for value in (observed['build_scope'], expected['build_scope']):
        if not (type(value) is bool):
            return "UNKNOWN"
    for value in (observed['runtime_scope'], expected['runtime_scope']):
        if not (type(value) is bool):
            return "UNKNOWN"
    if type(capture['saved']) is not bool or capture['saved'] != True:
        return "UNKNOWN"
    if type(capture['repository_override_resolved']) is not bool or capture['repository_override_resolved'] != True:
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
# HTH Guide Excerpt: end monitor-inspect-3-1-variable-type-build-scope-runtime-scope

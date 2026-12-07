#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: businessmap-2.2
#   guide: https://howtoharden.com/guides/businessmap/#businessmap/tm-2-2/monitor-businessmap-2-2-paths
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://knowledgebase.businessmap.io/hc/en-us/articles/360012393692-Businessmap-REST-API
# HTH Guide Excerpt: begin monitor-businessmap-2-2-paths
"""Compare the tenant-specific retained OpenAPI document's paths map, projecting the candidate Users paths and their HTTP method names with empty operation objects after stripping all details with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-businessmap.json, entry monitor-businessmap-2-2-paths.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the tenant-specific retained OpenAPI document's paths map, projecting the
candidate Users paths and their HTTP method names with empty operation objects
after stripping all details, retain only paths. Replace identities and resource
identifiers with case-local aliases.

Evidence limit: Missing or malformed paths, unknown specification lineage or
another tenant's generic documentation are unknown. A documented method does not
prove access.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'specification', 'paths_projection_complete')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != "The tenant-specific retained OpenAPI document's paths map, projecting the candidate Users paths and their HTTP method names with empty operation objects after stripping all details" or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('paths',)
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['paths'], expected['paths']):
        if not (type(value) is dict and set(value) <= {"/users", "/api/v2/users"}):
            return "UNKNOWN"
    for record in (observed, expected):
        paths = record['paths']
        for methods in paths.values():
            if type(methods) is not dict or not methods.keys() <= {"get", "post", "put", "patch", "delete", "head", "options", "trace"}:
                return "UNKNOWN"
            if any(operation != {} for operation in methods.values()):
                return "UNKNOWN"
        record['paths'] = {path for path, methods in paths.items() if "get" in methods}
    if not expected['paths']:
        return "UNKNOWN"
    if type(capture['specification']) is not str or capture['specification'] != 'OpenAPI-3':
        return "UNKNOWN"
    if type(capture['paths_projection_complete']) is not bool or capture['paths_projection_complete'] != True:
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
# HTH Guide Excerpt: end monitor-businessmap-2-2-paths

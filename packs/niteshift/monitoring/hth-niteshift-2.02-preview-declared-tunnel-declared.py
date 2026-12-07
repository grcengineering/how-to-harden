#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: niteshift-2.2
#   guide: https://howtoharden.com/guides/niteshift/#niteshift/tm-2-2/monitor-niteshift-2-2-preview-declared-tunnel-declared
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-07): https://docs.niteshift.dev/environment-configuration/services
# HTH Guide Excerpt: begin monitor-niteshift-2-2-preview-declared-tunnel-declared
"""Compare one internal service's saved manifest declarations for preview port and public tunnel, without addresses with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-niteshift.json, entry monitor-niteshift-2-2-preview-declared-tunnel-declared.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From one internal service's saved manifest declarations for preview port and
public tunnel, without addresses, retain only preview_declared, tunnel_declared.
Replace identities and resource identifiers with case-local aliases.

Evidence limit: An unresolved service revision or runtime overrides prevent
conclusions about effective exposure.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'reviewed_revision_bound')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != "One internal service's saved manifest declarations for preview port and public tunnel, without addresses" or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('preview_declared', 'tunnel_declared')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['preview_declared'], expected['preview_declared']):
        if not (type(value) is bool):
            return "UNKNOWN"
    for value in (observed['tunnel_declared'], expected['tunnel_declared']):
        if not (type(value) is bool):
            return "UNKNOWN"
    if type(capture['reviewed_revision_bound']) is not bool or capture['reviewed_revision_bound'] != True:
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
# HTH Guide Excerpt: end monitor-niteshift-2-2-preview-declared-tunnel-declared

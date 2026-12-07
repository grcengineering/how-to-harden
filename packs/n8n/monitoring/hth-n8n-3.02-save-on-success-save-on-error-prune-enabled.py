#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: n8n-3.2
#   guide: https://howtoharden.com/guides/n8n/#n8n/tm-3-2/monitor-n8n-3-2-save-on-success-save-on-error-prune-enabled
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-07): https://docs.n8n.io/deploy/host-n8n/configure-n8n/basic-configuration/use-environment-variables/executions.md
# HTH Guide Excerpt: begin monitor-n8n-3-2-save-on-success-save-on-error-prune-enabled
"""Compare the effective save-on-success, save-on-error and pruning settings for the selected self-hosted deployment with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-n8n.json, entry monitor-n8n-3-2-save-on-success-save-on-error-prune-enabled.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the effective save-on-success, save-on-error and pruning settings for the
selected self-hosted deployment, retain only save_on_success, save_on_error,
prune_enabled. Replace identities and resource identifiers with case-local
aliases.

Evidence limit: Unresolved configuration precedence or a different storage
backend leaves effective retention unknown.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'deployment', 'precedence_resolved')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'The effective save-on-success, save-on-error and pruning settings for the selected self-hosted deployment' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('save_on_success', 'save_on_error', 'prune_enabled')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['save_on_success'], expected['save_on_success']):
        if not (type(value) is str and value in ('none', 'all')):
            return "UNKNOWN"
    for value in (observed['save_on_error'], expected['save_on_error']):
        if not (type(value) is str and value in ('none', 'all')):
            return "UNKNOWN"
    for value in (observed['prune_enabled'], expected['prune_enabled']):
        if not (type(value) is bool):
            return "UNKNOWN"
    if type(capture['deployment']) is not str or capture['deployment'] != 'self-hosted':
        return "UNKNOWN"
    if type(capture['precedence_resolved']) is not bool or capture['precedence_resolved'] != True:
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
# HTH Guide Excerpt: end monitor-n8n-3-2-save-on-success-save-on-error-prune-enabled

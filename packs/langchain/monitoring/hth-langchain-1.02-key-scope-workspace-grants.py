#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: langchain-1.2
#   guide: https://howtoharden.com/guides/langchain/#langchain/tm-1-2/monitor-langchain-1-2-key-scope-workspace-grants
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-07): https://docs.langchain.com/langsmith/create-account-api-key
# HTH Guide Excerpt: begin monitor-langchain-1-2-key-scope-workspace-grants
"""Compare the key owner's saved service-key scope selection and assigned workspace aliases, without key material with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-langchain.json, entry monitor-langchain-1-2-key-scope-workspace-grants.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the key owner's saved service-key scope selection and assigned workspace
aliases, without key material, retain only key_scope, workspace_grants. Replace
identities and resource identifiers with case-local aliases.

Evidence limit: A PAT, tracing key or partially visible workspace list cannot
establish this service-key scope.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'key_kind', 'all_workspace_grants_visible')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != "The key owner's saved service-key scope selection and assigned workspace aliases, without key material" or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('key_scope', 'workspace_grants')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['key_scope'], expected['key_scope']):
        if not (type(value) is str and value in ('specific_workspaces', 'full_organization')):
            return "UNKNOWN"
    for value in (observed['workspace_grants'], expected['workspace_grants']):
        if not (isinstance(value, list) and len(value) <= 256 and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['workspace_grants'] = set(observed['workspace_grants'])
    expected['workspace_grants'] = set(expected['workspace_grants'])
    if expected["key_scope"] != "specific_workspaces" or not expected["workspace_grants"]:
        return "UNKNOWN"
    if type(capture['key_kind']) is not str or capture['key_kind'] != 'service-key':
        return "UNKNOWN"
    if type(capture['all_workspace_grants_visible']) is not bool or capture['all_workspace_grants_visible'] != True:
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
# HTH Guide Excerpt: end monitor-langchain-1-2-key-scope-workspace-grants

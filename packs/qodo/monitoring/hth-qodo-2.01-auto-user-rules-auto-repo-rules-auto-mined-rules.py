#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: qodo-2.1
#   guide: https://howtoharden.com/guides/qodo/#qodo/tm-2-1/monitor-qodo-2-1-auto-user-rules-auto-repo-rules-auto-mined-rules
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://docs.qodo.ai/configuration/context
# HTH Guide Excerpt: begin monitor-qodo-2-1-auto-user-rules-auto-repo-rules-auto-mined-rules
"""Compare the resolved review-standard choices for non-admin suggestions, repository-imported rules and Rule Miner in the applicable organization/repository scope with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-qodo.json, entry monitor-qodo-2-1-auto-user-rules-auto-repo-rules-auto-mined-rules.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the resolved review-standard choices for non-admin suggestions, repository-
imported rules and Rule Miner in the applicable organization/repository scope,
retain only auto_user_rules, auto_repo_rules, auto_mined_rules. Replace
identities and resource identifiers with case-local aliases.

Evidence limit: A pending queue alone cannot show which rules were already
active.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'deployment_surface', 'override_scope_resolved')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'The resolved review-standard choices for non-admin suggestions, repository-imported rules and Rule Miner in the applicable organization/repository scope' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('auto_user_rules', 'auto_repo_rules', 'auto_mined_rules')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['auto_user_rules'], expected['auto_user_rules']):
        if not (type(value) is bool):
            return "UNKNOWN"
    for value in (observed['auto_repo_rules'], expected['auto_repo_rules']):
        if not (type(value) is bool):
            return "UNKNOWN"
    for value in (observed['auto_mined_rules'], expected['auto_mined_rules']):
        if not (type(value) is bool):
            return "UNKNOWN"
    if type(capture['deployment_surface']) is not str or capture['deployment_surface'] != 'hosted-Qodo':
        return "UNKNOWN"
    if type(capture['override_scope_resolved']) is not bool or capture['override_scope_resolved'] != True:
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
# HTH Guide Excerpt: end monitor-qodo-2-1-auto-user-rules-auto-repo-rules-auto-mined-rules

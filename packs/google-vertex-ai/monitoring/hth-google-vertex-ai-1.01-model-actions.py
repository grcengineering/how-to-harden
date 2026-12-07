#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: google-vertex-ai-1.1
#   guide: https://howtoharden.com/guides/google-vertex-ai/#google-vertex-ai/tm-1-1/monitor-google-vertex-ai-1-1-model-actions
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/control-model-access
# HTH Guide Excerpt: begin monitor-google-vertex-ai-1-1-model-actions
"""Compare the effective vertexai.allowedModels policy's explicit allow-only model/action entries projected to redacted model alias and action pairs with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-google-vertex-ai.json, entry monitor-google-vertex-ai-1-1-model-actions.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the effective vertexai.allowedModels policy's explicit allow-only
model/action entries projected to redacted model alias and action pairs, retain
only model_actions. Replace identities and resource identifiers with case-local
aliases.

Evidence limit: Only unconditional explicit model-level allow entries for
predict, deploy and tune are supported here; broad, conditional or deny rules
are unknown.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'policy_view', 'rule_form')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != "The effective vertexai.allowedModels policy's explicit allow-only model/action entries projected to redacted model alias and action pairs" or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('model_actions',)
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['model_actions'], expected['model_actions']):
        if not (isinstance(value, list) and len(value) <= 256 and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['model_actions'] = set(observed['model_actions'])
    expected['model_actions'] = set(expected['model_actions'])
    if type(capture['policy_view']) is not str or capture['policy_view'] != 'effective':
        return "UNKNOWN"
    if type(capture['rule_form']) is not str or capture['rule_form'] != 'unconditional-model-allowlist':
        return "UNKNOWN"
    for values in (expected["model_actions"], observed["model_actions"]):
        if any(not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}:(?:predict|deploy|tune)", item) for item in values):
            return "UNKNOWN"
    if not expected["model_actions"]:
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
# HTH Guide Excerpt: end monitor-google-vertex-ai-1-1-model-actions

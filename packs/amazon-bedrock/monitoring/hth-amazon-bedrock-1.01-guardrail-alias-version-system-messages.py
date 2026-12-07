#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: amazon-bedrock-1.1
#   guide: https://howtoharden.com/guides/amazon-bedrock/#amazon-bedrock/tm-1-1/monitor-amazon-bedrock-1-1-guardrail-alias-version-system-messages
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-enforcements.html
# HTH Guide Excerpt: begin monitor-amazon-bedrock-1-1-guardrail-alias-version-system-messages
"""Compare the regional account enforcement record with guardrail alias, numeric version and resolved system and message evaluation modes with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-amazon-bedrock.json, entry monitor-amazon-bedrock-1-1-guardrail-alias-version-system-messages.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the regional account enforcement record with guardrail alias, numeric
version and resolved system and message evaluation modes, retain only
guardrail_alias, version, system, messages. Replace identities and resource
identifiers with case-local aliases.

Evidence limit: A DRAFT version, unlinked version number or organization-only
configuration leaves this observation unknown.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'enforcement_scope', 'guardrail_state')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'The regional account enforcement record with guardrail alias, numeric version and resolved system and message evaluation modes' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('guardrail_alias', 'version', 'system', 'messages')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['guardrail_alias'], expected['guardrail_alias']):
        if not (isinstance(value, list) and len(value) <= 256 and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['guardrail_alias'] = set(observed['guardrail_alias'])
    expected['guardrail_alias'] = set(expected['guardrail_alias'])
    for value in (observed['version'], expected['version']):
        if not (type(value) is int and 1 <= value <= 99999999):
            return "UNKNOWN"
    for value in (observed['system'], expected['system']):
        if not (type(value) is str and value in ('Comprehensive', 'Selective')):
            return "UNKNOWN"
    for value in (observed['messages'], expected['messages']):
        if not (type(value) is str and value in ('Comprehensive', 'Selective')):
            return "UNKNOWN"
    if len(expected['guardrail_alias']) != 1 or len(observed['guardrail_alias']) != 1:
        return "UNKNOWN"
    if type(capture['enforcement_scope']) is not str or capture['enforcement_scope'] != 'account':
        return "UNKNOWN"
    if type(capture['guardrail_state']) is not str or capture['guardrail_state'] != 'published':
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
# HTH Guide Excerpt: end monitor-amazon-bedrock-1-1-guardrail-alias-version-system-messages

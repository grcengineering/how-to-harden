#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: kernel-1.2
#   guide: https://howtoharden.com/guides/kernel/#kernel/tm-1-2/monitor-kernel-1-2-expires-at
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-07): https://www.kernel.sh/docs/info/api-keys
# HTH Guide Excerpt: begin monitor-kernel-1-2-expires-at
"""Compare the expiry metadata of one key, retaining only the timestamp or the local label never for explicitly non-expiring keys with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-kernel.json, entry monitor-kernel-1-2-expires-at.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the expiry metadata of one key, retaining only the timestamp or the local
label never for explicitly non-expiring keys, retain only expires_at. Replace
identities and resource identifiers with case-local aliases.

Evidence limit: An undocumented null representation, unrecognized time zone or
missing inventory field is unknown.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'resource', 'explicit_expiry_metadata')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'The expiry metadata of one key, retaining only the timestamp or the local label never for explicitly non-expiring keys' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('expires_at',)
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['expires_at'], expected['expires_at']):
        if not (type(value) is str and (value == "never" or instant(value).utcoffset() is not None)):
            return "UNKNOWN"
    if expected['expires_at'] == 'never' or instant(expected['expires_at']) <= instant(approval['review_at']):
        return "UNKNOWN"
    expected['expires_at'] = instant(expected['expires_at'])
    if observed['expires_at'] != 'never':
        observed['expires_at'] = instant(observed['expires_at'])
    if type(capture['resource']) is not str or capture['resource'] != 'API-key':
        return "UNKNOWN"
    if type(capture['explicit_expiry_metadata']) is not bool or capture['explicit_expiry_metadata'] != True:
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
# HTH Guide Excerpt: end monitor-kernel-1-2-expires-at

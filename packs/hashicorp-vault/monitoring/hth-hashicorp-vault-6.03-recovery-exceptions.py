#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: hashicorp-vault-6.3
#   guide: https://howtoharden.com/guides/hashicorp-vault/#hashicorp-vault/tm-6-3/monitor-hashicorp-vault-6-3-recovery-exceptions
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://developer.hashicorp.com/vault/docs/configuration
# HTH Guide Excerpt: begin monitor-hashicorp-vault-6-3-recovery-exceptions
"""Compare Vault 2.x resolved recovery endpoint authentication exceptions with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-hashicorp-vault.json, entry monitor-hashicorp-vault-6-3-recovery-exceptions.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
A verdict covers this observation at the specified review time.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'release_family')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'Vault 2.x resolved recovery endpoint authentication exceptions' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('enable_unauthenticated_access',)
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['enable_unauthenticated_access'], expected['enable_unauthenticated_access']):
        if not (isinstance(value, list) and all(isinstance(v, str) and v in ('rekey', 'generate-root', 'generate-operation-token') for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['enable_unauthenticated_access'] = set(observed['enable_unauthenticated_access'])
    expected['enable_unauthenticated_access'] = set(expected['enable_unauthenticated_access'])
    if approval["release_family"] != "Vault 2.x" or capture["release_family"] != approval["release_family"]:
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
# HTH Guide Excerpt: end monitor-hashicorp-vault-6-3-recovery-exceptions

#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: zoho-one-1.2
#   guide: https://howtoharden.com/guides/zoho-one/#zoho-one/tm-1-2/monitor-zoho-one-1-2-role-code-status-code
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-07): https://www.zoho.com/directory/api/v2/users/
# HTH Guide Excerpt: begin monitor-zoho-one-1-2-role-code-status-code
"""Compare a successful organization-scoped Get User read projecting users.user_role and users.user_status from the expected subject with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-zoho-one.json, entry monitor-zoho-one-1-2-role-code-status-code.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From a successful organization-scoped Get User read projecting users.user_role
and users.user_status from the expected subject, retain only role_code,
status_code. Replace identities and resource identifiers with case-local
aliases.

Evidence limit: Unresolved code meanings or absent and mismatched identifiers
preclude interpretation.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'http_status', 'directory_status_code', 'returned_user_matches', 'code_meanings_verified')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'A successful organization-scoped Get User read projecting users.user_role and users.user_status from the expected subject' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('role_code', 'status_code')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['role_code'], expected['role_code']):
        if not (type(value) is int and 0 <= value <= 2147483647):
            return "UNKNOWN"
    for value in (observed['status_code'], expected['status_code']):
        if not (type(value) is int and 0 <= value <= 2147483647):
            return "UNKNOWN"
    if type(capture['http_status']) is not int or capture['http_status'] != 200:
        return "UNKNOWN"
    if type(capture['directory_status_code']) is not int or capture['directory_status_code'] != 200:
        return "UNKNOWN"
    if type(capture['returned_user_matches']) is not bool or capture['returned_user_matches'] != True:
        return "UNKNOWN"
    if type(capture['code_meanings_verified']) is not bool or capture['code_meanings_verified'] != True:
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
# HTH Guide Excerpt: end monitor-zoho-one-1-2-role-code-status-code

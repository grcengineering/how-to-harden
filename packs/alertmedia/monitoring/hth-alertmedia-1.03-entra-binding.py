#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: alertmedia-1.3
#   guide: https://howtoharden.com/guides/alertmedia/#alertmedia/tm-1-3/monitor-alertmedia-1-3-entra-binding
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://learn.microsoft.com/graph/api/serviceprincipal-get
# HTH Guide Excerpt: begin monitor-alertmedia-1-3-entra-binding
"""Compare Admin API Microsoft Graph standard AlertMedia service principal with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-alertmedia.json, entry monitor-alertmedia-1-3-entra-binding.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
Use a retained successful Graph service-principal read bound to the approved
object and independent application alias. Project all reply URLs and identifier
names to stable aliases, retaining unexpected entries. Exclude literal URLs.

Evidence limit: An unresolved object, custom federation setup or unconfirmed
domain is insufficient.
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
    if type(approval) is not dict or set(approval) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'review_at', 'max_age_seconds', 'expected', 'binding_kind')):
        return "UNKNOWN"
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'binding_kind', 'http_status')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'Admin API Microsoft Graph standard AlertMedia service principal' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('appRoleAssignmentRequired', 'profile_alias', 'reply_bindings', 'identifier_names')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    if type(capture["http_status"]) is not int or capture["http_status"] != 200:
        return "UNKNOWN"
    for value in (observed['appRoleAssignmentRequired'], expected['appRoleAssignmentRequired']):
        if not (type(value) is bool):
            return "UNKNOWN"
    for value in (observed['profile_alias'], expected['profile_alias']):
        if not (isinstance(value, list) and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['profile_alias'] = set(observed['profile_alias'])
    expected['profile_alias'] = set(expected['profile_alias'])
    for value in (observed['reply_bindings'], expected['reply_bindings']):
        if not (isinstance(value, list) and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['reply_bindings'] = set(observed['reply_bindings'])
    expected['reply_bindings'] = set(expected['reply_bindings'])
    for value in (observed['identifier_names'], expected['identifier_names']):
        if not (isinstance(value, list) and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['identifier_names'] = set(observed['identifier_names'])
    expected['identifier_names'] = set(expected['identifier_names'])
    if len(expected['profile_alias']) != 1 or len(observed['profile_alias']) != 1:
        return "UNKNOWN"
    if approval['binding_kind'] != 'standard-vendor-gallery' or capture['binding_kind'] != 'standard-vendor-gallery':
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
# HTH Guide Excerpt: end monitor-alertmedia-1-3-entra-binding

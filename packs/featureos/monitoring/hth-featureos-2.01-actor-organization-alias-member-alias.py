#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: featureos-2.1
#   guide: https://howtoharden.com/guides/featureos/#featureos/tm-2-1/monitor-featureos-2-1-actor-organization-alias-member-alias
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://developers.featureos.app/docs/oauth-apps/access-tokens
# HTH Guide Excerpt: begin monitor-featureos-2-1-actor-organization-alias-member-alias
"""Compare an existing successful session_info response obtained with posts:read and independently aliased organization.id and user.id with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-featureos.json, entry monitor-featureos-2-1-actor-organization-alias-member-alias.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From an existing successful session_info response obtained with posts:read and
independently aliased organization.id and user.id, retain only actor,
organization_alias, member_alias. Replace identities and resource identifiers
with case-local aliases.

Evidence limit: A token with an unknown organization mapping, a failed request
or absent actor cannot provide binding evidence.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'http_status', 'response_success', 'endpoint')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'An existing successful session_info response obtained with posts:read and independently aliased organization.id and user.id' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('actor', 'organization_alias', 'member_alias')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['actor'], expected['actor']):
        if not (type(value) is str and value in ('app', 'self')):
            return "UNKNOWN"
    for value in (observed['organization_alias'], expected['organization_alias']):
        if not (isinstance(value, list) and len(value) <= 256 and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['organization_alias'] = set(observed['organization_alias'])
    expected['organization_alias'] = set(expected['organization_alias'])
    for value in (observed['member_alias'], expected['member_alias']):
        if not (isinstance(value, list) and len(value) <= 256 and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['member_alias'] = set(observed['member_alias'])
    expected['member_alias'] = set(expected['member_alias'])
    if len(expected['organization_alias']) != 1 or len(observed['organization_alias']) != 1:
        return "UNKNOWN"
    if len(expected['member_alias']) != 1 or len(observed['member_alias']) != 1:
        return "UNKNOWN"
    if type(capture['http_status']) is not int or capture['http_status'] != 200:
        return "UNKNOWN"
    if type(capture['response_success']) is not bool or capture['response_success'] != True:
        return "UNKNOWN"
    if type(capture['endpoint']) is not str or capture['endpoint'] != 'session_info':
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
# HTH Guide Excerpt: end monitor-featureos-2-1-actor-organization-alias-member-alias

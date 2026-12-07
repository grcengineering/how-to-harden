#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: qualtrics-xm-1.3
#   guide: https://howtoharden.com/guides/qualtrics-xm/#qualtrics-xm/tm-1-3/monitor-qualtrics-xm-1-3-division-alias-account-expiration
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-07): https://developer-docs.qualtrics.com/docs/public-api/guides/common-tasks/managing-users/
# HTH Guide Excerpt: begin monitor-qualtrics-xm-1-3-division-alias-account-expiration
"""Compare the authorized custodian's single user-read response bound to the expected brand and user, projecting only a non-null division alias and an unambiguous timestamp with timezone from accountExpirationDate with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-qualtrics-xm.json, entry monitor-qualtrics-xm-1-3-division-alias-account-expiration.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the authorized custodian's single user-read response bound to the expected
brand and user, projecting only a non-null division alias and an unambiguous
timestamp with timezone from accountExpirationDate, retain only division_alias,
account_expiration. Replace identities and resource identifiers with case-local
aliases.

Evidence limit: A missing division, absent expiration or date without a verified
timezone yields UNKNOWN. One record cannot establish actual deactivation or
complete brand membership.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'http_status', 'brand_and_user_resolved')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != "The authorized custodian's single user-read response bound to the expected brand and user, projecting only a non-null division alias and an unambiguous timestamp with timezone from accountExpirationDate" or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('division_alias', 'account_expiration')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['division_alias'], expected['division_alias']):
        if not (isinstance(value, list) and len(value) <= 256 and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['division_alias'] = set(observed['division_alias'])
    expected['division_alias'] = set(expected['division_alias'])
    for value in (observed['account_expiration'], expected['account_expiration']):
        if not (type(value) is str and instant(value).utcoffset() is not None):
            return "UNKNOWN"
    observed['account_expiration'] = instant(observed['account_expiration'])
    expected['account_expiration'] = instant(expected['account_expiration'])
    if expected['account_expiration'] <= instant(approval["review_at"]):
        return "UNKNOWN"
    if len(expected['division_alias']) != 1 or len(observed['division_alias']) != 1:
        return "UNKNOWN"
    if type(capture['http_status']) is not int or capture['http_status'] != 200:
        return "UNKNOWN"
    if type(capture['brand_and_user_resolved']) is not bool or capture['brand_and_user_resolved'] != True:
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
# HTH Guide Excerpt: end monitor-qualtrics-xm-1-3-division-alias-account-expiration

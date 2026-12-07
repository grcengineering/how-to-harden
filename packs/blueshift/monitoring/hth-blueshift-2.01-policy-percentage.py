#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: blueshift-2.1
#   guide: https://howtoharden.com/guides/blueshift/#blueshift/tm-2-1/monitor-blueshift-2-1-policy-percentage
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://support-blueshift.blueconic.com/en/articles/810285-email-authentication-spf-dkim-dmarc
# HTH Guide Excerpt: begin monitor-blueshift-2-1-policy-percentage
"""Compare a retained exact-domain DNS observation with one unambiguous DMARC1 record, projecting its p policy and effective pct with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-blueshift.json, entry monitor-blueshift-2-1-policy-percentage.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From a retained exact-domain DNS observation with one unambiguous DMARC1 record,
projecting its p policy and effective pct, retain only policy, percentage.
Replace identities and resource identifiers with case-local aliases.

Evidence limit: Use 100 only for an unambiguous omitted pct or explicit 100.
Unknown for a conflicting tag, multiple records, query error or parent-domain-
only evidence.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'owner_match', 'dmarc_records', 'tags_unambiguous')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'A retained exact-domain DNS observation with one unambiguous DMARC1 record, projecting its p policy and effective pct' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('policy', 'percentage')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['policy'], expected['policy']):
        if not (type(value) is str and value in ('reject', 'quarantine', 'none')):
            return "UNKNOWN"
    for value in (observed['percentage'], expected['percentage']):
        if not (type(value) is int and 0 <= value <= 100):
            return "UNKNOWN"
    if expected["policy"] == "none" or expected["percentage"] == 0:
        return "UNKNOWN"
    if type(capture['owner_match']) is not str or capture['owner_match'] != 'exact-from-domain':
        return "UNKNOWN"
    if type(capture['dmarc_records']) is not int or capture['dmarc_records'] != 1:
        return "UNKNOWN"
    if type(capture['tags_unambiguous']) is not bool or capture['tags_unambiguous'] != True:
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
# HTH Guide Excerpt: end monitor-blueshift-2-1-policy-percentage

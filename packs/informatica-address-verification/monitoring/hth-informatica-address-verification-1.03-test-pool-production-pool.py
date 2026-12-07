#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: informatica-address-verification-1.3
#   guide: https://howtoharden.com/guides/informatica-address-verification/#informatica-address-verification/tm-1-3/monitor-informatica-address-verification-1-3-test-pool-production-pool
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-07): https://docs.informatica.com/content/dam/source/GUID-E/GUID-E5B8922B-C1A0-400D-9126-8758BDAEA0BC/3/en/IAV_620_DeveloperGuide_en.pdf
# HTH Guide Excerpt: begin monitor-informatica-address-verification-1-3-test-pool-production-pool
"""Compare the distinct TEST and PRODUCTION PoolType presence for one transaction type in a successful EU transaction-details response with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-informatica-address-verification.json, entry monitor-informatica-address-verification-1-3-test-pool-production-pool.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the distinct TEST and PRODUCTION PoolType presence for one transaction type
in a successful EU transaction-details response, retain only test_pool,
production_pool. Replace identities and resource identifiers with case-local
aliases.

Evidence limit: Unrecognized pool types, failed status or an incomplete array
are unknown. This checks presence only.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'report_region', 'status', 'transaction_type', 'all_pool_types_recognized')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'The distinct TEST and PRODUCTION PoolType presence for one transaction type in a successful EU transaction-details response' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('test_pool', 'production_pool')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['test_pool'], expected['test_pool']):
        if not (type(value) is bool):
            return "UNKNOWN"
    for value in (observed['production_pool'], expected['production_pool']):
        if not (type(value) is bool):
            return "UNKNOWN"
    if type(capture['report_region']) is not str or capture['report_region'] != 'EU':
        return "UNKNOWN"
    if type(capture['status']) is not str or capture['status'] != 'Ok':
        return "UNKNOWN"
    if type(capture['transaction_type']) is not str or capture['transaction_type'] != 'BATCH':
        return "UNKNOWN"
    if type(capture['all_pool_types_recognized']) is not bool or capture['all_pool_types_recognized'] != True:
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
# HTH Guide Excerpt: end monitor-informatica-address-verification-1-3-test-pool-production-pool

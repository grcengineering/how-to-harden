#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: oracle-fusion-cloud-erp-1.2
#   guide: https://howtoharden.com/guides/oracle-fusion-cloud-erp/#oracle-fusion-cloud-erp/tm-1-2/monitor-oracle-fusion-cloud-erp-1-2-business-unit-assignment
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://docs.oracle.com/en/cloud/saas/financials/26d/farfa/op-datasecurities-userroledataassignmentid-get.html
# HTH Guide Excerpt: begin monitor-oracle-fusion-cloud-erp-1-2-business-unit-assignment
"""Compare Admin API Oracle Financials single-part Business unit dataSecurities item with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-oracle-fusion-cloud-erp.json, entry monitor-oracle-fusion-cloud-erp-1-2-business-unit-assignment.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
For one complete single-part Business unit assignment, retain a role alias and a
unit alias from the existing successful dataSecurities item. Exclude identifiers
and financial records.

Evidence limit: A multipart context, unresolved role, or incomplete assignment
cannot support this comparison.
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
    if type(approval) is not dict or set(approval) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'review_at', 'max_age_seconds', 'expected', 'context_kind')):
        return "UNKNOWN"
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'context_kind', 'http_status')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'Admin API Oracle Financials single-part Business unit dataSecurities item' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('role_alias', 'unit_alias')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    if type(capture["http_status"]) is not int or capture["http_status"] != 200:
        return "UNKNOWN"
    for value in (observed['role_alias'], expected['role_alias']):
        if not (isinstance(value, list) and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['role_alias'] = set(observed['role_alias'])
    expected['role_alias'] = set(expected['role_alias'])
    for value in (observed['unit_alias'], expected['unit_alias']):
        if not (isinstance(value, list) and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['unit_alias'] = set(observed['unit_alias'])
    expected['unit_alias'] = set(expected['unit_alias'])
    if len(expected['role_alias']) != 1 or len(observed['role_alias']) != 1:
        return "UNKNOWN"
    if len(expected['unit_alias']) != 1 or len(observed['unit_alias']) != 1:
        return "UNKNOWN"
    if approval['context_kind'] != 'single-part-Business-unit' or capture['context_kind'] != 'single-part-Business-unit':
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
# HTH Guide Excerpt: end monitor-oracle-fusion-cloud-erp-1-2-business-unit-assignment

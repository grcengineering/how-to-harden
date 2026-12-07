#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: coupa-3.1
#   guide: https://howtoharden.com/guides/coupa/#coupa/tm-3-1/monitor-coupa-3-1-approval-disposition
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://compass.coupa.com/en-us/products/product-documentation/integration-technical-documentation/the-coupa-core-api/resources/transactional-resources/approvals-api-%28approvals%29
# HTH Guide Excerpt: begin monitor-coupa-3-1-approval-disposition
"""Review approval disposition for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-coupa.json, entry monitor-coupa-3-1-approval-disposition.
The reviewer binds tenant, parent, subject, source artifact and review time. Use only
a complete, successful projection. The custodian binds the redacted evidence
reference to the independent review case. Omit all content and credential values.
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
    tenant, subject = approval["tenant"], approval["subject"]
    if not all(isinstance(v, str) and v.strip() == v and v for v in (tenant, subject)):
        return "UNKNOWN"
    if capture["tenant"] != tenant or capture["subject"] != subject:
        return "UNKNOWN"
    if capture["artifact"] != 'Approvals API / previous decision' or approval["artifact"] != capture["artifact"]:
        return "UNKNOWN"
    parent = approval["parent"]
    if type(parent) is not str or not parent.strip() or capture["parent"] != parent:
        return "UNKNOWN"
    reference = approval["evidence_ref"]
    if not isinstance(reference, str) or not reference.strip() or capture["evidence_ref"] != reference:
        return "UNKNOWN"
    if capture["complete"] is not True:
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    response = capture["response"]
    if type(response) is not dict or set(response) != {"rows"}:
        return "UNKNOWN"
    rows = response["rows"]
    if type(rows) is not list or len(rows) != 1:
        return "UNKNOWN"
    record = rows[0]
    if type(record) is not dict or set(record) != {'status', 'updated-at', 'approval-chain-id', 'id'}:
        return "UNKNOWN"
    if record['id'] != subject:
        return "UNKNOWN"
    if type(record['approval-chain-id']) is not str or record['approval-chain-id'] != approval["qualifiers"]['approval-chain-id']:
        return "UNKNOWN"
    event_time = instant(record['updated-at'])
    if event_time > instant(capture["captured_at"]):
        return "UNKNOWN"
    if (instant(approval["review_at"]) - event_time).total_seconds() > window:
        return "UNKNOWN"
    observed = record['status']
    approved = approval["expected"]
    if type(observed) is not str or type(approved) is not str:
        return "UNKNOWN"
    if not observed.strip() or not approved.strip():
        return "UNKNOWN"
    return "PASS" if observed == approved else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-coupa-3-1-approval-disposition

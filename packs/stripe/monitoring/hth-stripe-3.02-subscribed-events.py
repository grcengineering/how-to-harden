#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: stripe-3.2
#   guide: https://howtoharden.com/guides/stripe/#stripe/tm-3-2/monitor-stripe-3-2-subscribed-events
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://docs.stripe.com/api/webhook_endpoints/object
# HTH Guide Excerpt: begin monitor-stripe-3-2-subscribed-events
"""Review subscribed events for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-stripe.json, entry monitor-stripe-3-2-subscribed-events.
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
    if capture["artifact"] != 'Webhook endpoint / enabled live-mode endpoint' or approval["artifact"] != capture["artifact"]:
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
    if type(record) is not dict or set(record) != {'id', 'enabled_events', 'status', 'livemode'}:
        return "UNKNOWN"
    if record['id'] != subject:
        return "UNKNOWN"
    if type(record['livemode']) is not bool or record['livemode'] != approval["qualifiers"]['livemode'] or record['livemode'] != True:
        return "UNKNOWN"
    if type(record['status']) is not str or record['status'] != approval["qualifiers"]['status'] or record['status'] != 'enabled':
        return "UNKNOWN"
    observed = record['enabled_events']
    approved = approval["expected"]
    for values in (observed, approved):
        if type(values) is not list or not values:
            return "UNKNOWN"
        if any(type(value) is not str or not value.strip() for value in values):
            return "UNKNOWN"
        if len(set(values)) != len(values):
            return "UNKNOWN"
    return "PASS" if set(observed) == set(approved) else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-stripe-3-2-subscribed-events

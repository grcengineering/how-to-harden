#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: hubspot-3.2
#   guide: https://howtoharden.com/guides/hubspot/#hubspot/tm-3-2/monitor-hubspot-3-2-window-maximum
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://developers.hubspot.com/docs/developer-tooling/platform/usage-guidelines
# HTH Guide Excerpt: begin monitor-hubspot-3-2-window-maximum
"""Review window maximum for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-hubspot.json, entry monitor-hubspot-3-2-window-maximum.
The reviewer binds tenant, parent, subject, source artifact and review time. Use only
the vendor fields in the fixture. Drop content, raw headers and credential values.
The named evidence owner selects an existing record and removes all other fields before review.
The rows wrapper and scope aliases are local evidence metadata; acquisition is separate.
The custodian attests completeness and binds the redacted row to its case.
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
    # The input envelope contains only provenance and the minimized observation.
    capture_fields = ('artifact', 'capture_succeeded', 'captured_at', 'complete', 'evidence_ref', 'http_status', 'parent', 'response', 'subject', 'tenant')
    if not isinstance(capture, dict) or set(capture) != set(capture_fields):
        return "UNKNOWN"
    tenant, subject = approval["tenant"], approval["subject"]
    if not all(isinstance(v, str) and v.strip() == v and v for v in (tenant, subject)):
        return "UNKNOWN"
    if capture["tenant"] != tenant or capture["subject"] != subject:
        return "UNKNOWN"
    if capture["artifact"] != 'API response headers / selected rolling window' or approval["artifact"] != capture["artifact"]:
        return "UNKNOWN"
    parent = approval["parent"]
    if type(parent) is not str or not parent.strip() or capture["parent"] != parent:
        return "UNKNOWN"
    evidence_ref = approval["evidence_ref"]
    if not isinstance(evidence_ref, str) or not evidence_ref.strip() or capture["evidence_ref"] != evidence_ref:
        return "UNKNOWN"
    if capture["complete"] is not True or capture["capture_succeeded"] is not True:
        return "UNKNOWN"
    if type(capture["http_status"]) is not int or capture["http_status"] != 200:
        return "UNKNOWN"
    qualifiers = approval["qualifiers"]
    if type(qualifiers) is not dict or set(qualifiers) != {'X-HubSpot-RateLimit-Interval-Milliseconds'}:
        return "UNKNOWN"
    if type(qualifiers['X-HubSpot-RateLimit-Interval-Milliseconds']) is not int or qualifiers['X-HubSpot-RateLimit-Interval-Milliseconds'] != 10000:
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
    if type(record) is not dict or set(record) != {'X-HubSpot-RateLimit-Max', 'X-HubSpot-RateLimit-Interval-Milliseconds'}:
        return "UNKNOWN"
    if type(record['X-HubSpot-RateLimit-Interval-Milliseconds']) is not int or record['X-HubSpot-RateLimit-Interval-Milliseconds'] != qualifiers['X-HubSpot-RateLimit-Interval-Milliseconds']:
        return "UNKNOWN"
    observed = record['X-HubSpot-RateLimit-Max']
    approved = approval["expected"]
    if type(observed) is not int or type(approved) is not int:
        return "UNKNOWN"
    if observed < 0 or approved < 0:
        return "UNKNOWN"
    if observed == 0 or approved == 0:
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
# HTH Guide Excerpt: end monitor-hubspot-3-2-window-maximum

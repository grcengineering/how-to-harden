#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: gmail-2.1
#   guide: https://howtoharden.com/guides/gmail/#gmail/tm-2-1/monitor-gmail-2-1-spoofing-and-authentication
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://docs.cloud.google.com/identity/docs/concepts/supported-policy-api-settings
# HTH Guide Excerpt: begin monitor-gmail-2-1-spoofing-and-authentication
"""Review spoofing and authentication for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-gmail.json, entry monitor-gmail-2-1-spoofing-and-authentication.
The reviewer binds tenant, parent, subject, source artifact and review time. Use only
the vendor fields in the fixture. Drop content, raw headers and credential values.
The rows wrapper, aliases and review metadata are local conventions. The custodian
selects and minimizes an existing authorized observation; this code never collects it.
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
    fields = ('artifact', 'capture_succeeded', 'captured_at', 'complete', 'evidence_ref', 'http_status', 'parent', 'response', 'subject', 'tenant')
    if not isinstance(capture, dict) or set(capture) != set(fields):
        return "UNKNOWN"
    tenant, subject = approval["tenant"], approval["subject"]
    if not all(isinstance(v, str) and v.strip() == v and v for v in (tenant, subject)):
        return "UNKNOWN"
    if capture["tenant"] != tenant or capture["subject"] != subject:
        return "UNKNOWN"
    if capture["artifact"] != 'Cloud Identity Policy / explicit setting.value for selected OU' or approval["artifact"] != capture["artifact"]:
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
    if type(qualifiers) is not dict or set(qualifiers) != {'setting.type'}:
        return "UNKNOWN"
    if type(qualifiers['setting.type']) is not str or qualifiers['setting.type'] != 'settings/gmail.spoofing_and_authentication':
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
    if type(record) is not dict or set(record) != {'detect_employee_name_spoofing', 'detect_unauthenticated_emails', 'detect_domain_spoofing_from_unauthenticated_senders', 'setting.type', 'detect_domain_name_spoofing', 'detect_groups_spoofing'}:
        return "UNKNOWN"
    if type(record['setting.type']) is not str or record['setting.type'] != qualifiers['setting.type']:
        return "UNKNOWN"
    observed = record['detect_domain_name_spoofing']
    approved = approval["expected"]
    if type(observed) is not bool or type(approved) is not bool:
        return "UNKNOWN"
    other = approval["other_settings"]
    if type(other) is not dict or set(other) != {'detect_domain_spoofing_from_unauthenticated_senders', 'detect_employee_name_spoofing', 'detect_unauthenticated_emails', 'detect_groups_spoofing'}:
        return "UNKNOWN"
    for setting, baseline in other.items():
        if type(record[setting]) is not bool or type(baseline) is not bool:
            return "UNKNOWN"
    if any(record[setting] != baseline for setting, baseline in other.items()):
        return "FAIL"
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
# HTH Guide Excerpt: end monitor-gmail-2-1-spoofing-and-authentication

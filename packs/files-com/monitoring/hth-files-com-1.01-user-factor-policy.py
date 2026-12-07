#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: files-com-1.1
#   guide: https://howtoharden.com/guides/files-com/#files-com/tm-1-1/monitor-files-com-1-1-user-factor-policy
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://developers.files.com/rest/resources/user-accounts/users/
# HTH Guide Excerpt: begin monitor-files-com-1-1-user-factor-policy
"""Review user factor policy for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-files-com.json, entry monitor-files-com-1-1-user-factor-policy.
The reviewer binds tenant, parent, subject, source artifact and review time. Use only
the vendor fields in the fixture. Drop content, raw headers and credential values.
The rows wrapper, case, custodian and scope aliases are local evidence metadata.
Use an existing authorized record. This program does not collect it.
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
    fields = ('artifact', 'capture_succeeded', 'captured_at', 'complete', 'custodian', 'evidence_ref', 'http_status', 'parent', 'response', 'subject', 'tenant')
    if not isinstance(capture, dict) or set(capture) != set(fields):
        return "UNKNOWN"
    custodian = approval["custodian"]
    if type(custodian) is not str or not custodian.strip() or capture["custodian"] != custodian:
        return "UNKNOWN"
    tenant, subject = approval["tenant"], approval["subject"]
    if not all(isinstance(v, str) and v.strip() == v and v for v in (tenant, subject)):
        return "UNKNOWN"
    if capture["tenant"] != tenant or capture["subject"] != subject:
        return "UNKNOWN"
    if capture["artifact"] != 'Users / active password user and explicit require_2fa value' or approval["artifact"] != capture["artifact"]:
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
    if type(qualifiers) is not dict or set(qualifiers) != {'authentication_method', 'disabled'}:
        return "UNKNOWN"
    if type(qualifiers['disabled']) is not bool or qualifiers['disabled'] != False:
        return "UNKNOWN"
    if type(qualifiers['authentication_method']) is not str or qualifiers['authentication_method'] != 'password':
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
    if type(record) is not dict or set(record) != {'authentication_method', 'disabled', 'require_2fa', 'active_2fa'}:
        return "UNKNOWN"
    if type(record['disabled']) is not bool or record['disabled'] != qualifiers['disabled']:
        return "UNKNOWN"
    if type(record['authentication_method']) is not str or record['authentication_method'] != qualifiers['authentication_method']:
        return "UNKNOWN"
    observed = record['require_2fa']
    approved = approval["expected"]
    if type(observed) is not str or type(approved) is not str:
        return "UNKNOWN"
    if not observed.strip() or not approved.strip():
        return "UNKNOWN"
    allowed = ('always_require', 'never_require', 'use_system_setting')
    if approved not in allowed or observed not in allowed:
        return "UNKNOWN"
    other = approval["other_settings"]
    if type(other) is not dict or set(other) != {"active_2fa"}:
        return "UNKNOWN"
    if type(other["active_2fa"]) is not bool or type(record["active_2fa"]) is not bool:
        return "UNKNOWN"
    return "PASS" if observed == approved and record["active_2fa"] == other["active_2fa"] else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-files-com-1-1-user-factor-policy

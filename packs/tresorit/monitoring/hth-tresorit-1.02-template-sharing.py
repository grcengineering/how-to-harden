#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: tresorit-1.2
#   guide: https://howtoharden.com/guides/tresorit/#tresorit/tm-1-2/monitor-tresorit-1-2-template-sharing
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://support.tresorit.com/hc/en-us/articles/360020362094-Tresorit-policy-settings-explained
# HTH Guide Excerpt: begin monitor-tresorit-1-2-template-sharing
"""Review template sharing for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-tresorit.json, entry monitor-tresorit-1-2-template-sharing.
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
    fields = ('artifact', 'capture_succeeded', 'captured_at', 'complete', 'custodian', 'evidence_ref', 'parent', 'response', 'subject', 'tenant')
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
    if capture["artifact"] != 'Assigned policy template / Folder sharing and Allowed devices (normalized selections)' or approval["artifact"] != capture["artifact"]:
        return "UNKNOWN"
    parent = approval["parent"]
    if type(parent) is not str or not parent.strip() or capture["parent"] != parent:
        return "UNKNOWN"
    evidence_ref = approval["evidence_ref"]
    if not isinstance(evidence_ref, str) or not evidence_ref.strip() or capture["evidence_ref"] != evidence_ref:
        return "UNKNOWN"
    if capture["complete"] is not True or capture["capture_succeeded"] is not True:
        return "UNKNOWN"
    qualifiers = approval["qualifiers"]
    if qualifiers != {}:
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
    if type(record) is not dict or set(record) != {'allowed_devices', 'folder_sharing'}:
        return "UNKNOWN"
    observed = record['folder_sharing']
    approved = approval["expected"]
    if type(observed) is not str or type(approved) is not str:
        return "UNKNOWN"
    if not observed.strip() or not approved.strip():
        return "UNKNOWN"
    allowed = ('disabled', 'subscription_only', 'allowed_users', 'enabled')
    if approved not in allowed or observed not in allowed:
        return "UNKNOWN"
    other = approval["other_settings"]
    if type(other) is not dict or set(other) != {'allowed_devices'}:
        return "UNKNOWN"
    platform_names = {"Windows", "Mac", "Linux", "iOS", "Android", "Windows Phone", "Web Browsers"}
    for devices in (record["allowed_devices"], other["allowed_devices"]):
        if type(devices) is not list or any(type(item) is not str or item not in platform_names for item in devices):
            return "UNKNOWN"
        if len(set(devices)) != len(devices):
            return "UNKNOWN"
    if set(record["allowed_devices"]) != set(other["allowed_devices"]):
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
# HTH Guide Excerpt: end monitor-tresorit-1-2-template-sharing

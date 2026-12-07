#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: zoho-workdrive-1.3
#   guide: https://howtoharden.com/guides/zoho-workdrive/#zoho-workdrive/tm-1-3/monitor-zoho-workdrive-1-3-activity-report-window
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://help.zoho.com/portal/en/kb/workdrive/admin-console/activity-report/articles/activity-report
# HTH Guide Excerpt: begin monitor-zoho-workdrive-1-3-activity-report-window
"""Review activity report window for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-zoho-workdrive.json, entry monitor-zoho-workdrive-1-3-activity-report-window.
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
    if capture["artifact"] != 'Business team activity CSV / scoped report and known sharing change count' or approval["artifact"] != capture["artifact"]:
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
    if type(record) is not dict or set(record) != {'matched_rows', 'filter_ref', 'window_start', 'window_end', 'total_rows'}:
        return "UNKNOWN"
    observed = record['matched_rows']
    approved = approval["expected"]
    if type(observed) is not int or type(approved) is not int:
        return "UNKNOWN"
    if observed < 0 or approved < 0:
        return "UNKNOWN"
    if not isinstance(approval["filter_ref"], str) or not approval["filter_ref"].strip() or record["filter_ref"] != approval["filter_ref"]:
        return "UNKNOWN"
    start, end = instant(record["window_start"]), instant(record["window_end"])
    if start != instant(approval["window_start"]) or end != instant(approval["window_end"]):
        return "UNKNOWN"
    if not 0 < (end - start).total_seconds() <= 604800 or end > instant(capture["captured_at"]):
        return "UNKNOWN"
    if (instant(approval["review_at"]) - end).total_seconds() > window:
        return "UNKNOWN"
    total = record["total_rows"]
    if type(total) is not int or total < observed or approved < 1:
        return "UNKNOWN"
    if total >= 100000:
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
# HTH Guide Excerpt: end monitor-zoho-workdrive-1-3-activity-report-window

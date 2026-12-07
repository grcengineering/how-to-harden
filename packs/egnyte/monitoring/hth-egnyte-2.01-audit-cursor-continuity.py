#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: egnyte-2.1
#   guide: https://howtoharden.com/guides/egnyte/#egnyte/tm-2-1/monitor-egnyte-2-1-audit-cursor-continuity
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://developers.egnyte.com/integration/cfs/api-docs/audit-reporting-api/v2
# HTH Guide Excerpt: begin monitor-egnyte-2-1-audit-cursor-continuity
"""Review audit cursor continuity for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-egnyte.json, entry monitor-egnyte-2-1-audit-cursor-continuity.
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
    if capture["artifact"] != 'Audit Reporting v2 / closed poll cycle and saved checkpoint' or approval["artifact"] != capture["artifact"]:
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
    if type(record) is not dict or set(record) != {'pages', 'saved_cursor'}:
        return "UNKNOWN"
    start = approval["start_cursor"]
    saved = record["saved_cursor"]
    if not all(isinstance(value, str) and value.strip() for value in (start, saved)):
        return "UNKNOWN"
    checkpoint_age = (instant(capture["captured_at"]) - instant(approval["checkpoint_at"])).total_seconds()
    if not 0 <= checkpoint_age < 604800:
        return "UNKNOWN"
    pages = record["pages"]
    if not isinstance(pages, list) or not 1 <= len(pages) <= 128:
        return "UNKNOWN"
    expected_cursor = start
    continuous = True
    seen = set()
    for index, page in enumerate(pages):
        if type(page) is not dict or set(page) != {"request_cursor", "nextCursor", "moreEvents", "http_status"}:
            return "UNKNOWN"
        if type(page["http_status"]) is not int or page["http_status"] != 200:
            return "UNKNOWN"
        current, following = page["request_cursor"], page["nextCursor"]
        if not all(isinstance(value, str) and value.strip() for value in (current, following)):
            return "UNKNOWN"
        if current in seen or page["moreEvents"] is not (index < len(pages) - 1):
            return "UNKNOWN"
        seen.add(current)
        if following in seen and (following != current or page["moreEvents"]):
            return "UNKNOWN"
        if current != expected_cursor:
            continuous = False
        expected_cursor = following
    return "PASS" if continuous and saved == expected_cursor else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-egnyte-2-1-audit-cursor-continuity

#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: sendgrid-4.1
#   guide: https://howtoharden.com/guides/sendgrid/#sendgrid/tm-4-1/monitor-sendgrid-4-1-daily-requests
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://www.twilio.com/docs/sendgrid/api-reference/stats/retrieve-global-email-statistics
# HTH Guide Excerpt: begin monitor-sendgrid-4-1-daily-requests
"""Review daily requests for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-sendgrid.json, entry monitor-sendgrid-4-1-daily-requests.
The reviewer binds tenant, parent, subject, source artifact and review time. Use only
the vendor fields in the fixture. Drop content, raw headers and credential values.
The rows wrapper, aliases and review metadata are local conventions. The custodian
selects and minimizes an existing authorized observation; this code never collects it.
The custodian attests completeness and binds the redacted row to its case.
A verdict covers this observation at the specified review time.
"""
import json
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo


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
    fields = ('artifact', 'capture_succeeded', 'captured_at', 'complete', 'evidence_ref', 'http_status', 'parent', 'report_zone', 'response', 'subject', 'tenant')
    if not isinstance(capture, dict) or set(capture) != set(fields):
        return "UNKNOWN"
    tenant, subject = approval["tenant"], approval["subject"]
    if not all(isinstance(v, str) and v.strip() == v and v for v in (tenant, subject)):
        return "UNKNOWN"
    if capture["tenant"] != tenant or capture["subject"] != subject:
        return "UNKNOWN"
    if capture["artifact"] != 'Global stats / complete closed account-local day and aggregate request count' or approval["artifact"] != capture["artifact"]:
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
    if type(record) is not dict or set(record) != {'requests', 'date'}:
        return "UNKNOWN"
    report_day = date.fromisoformat(record['date'])
    if record['date'] != report_day.isoformat() or approval["report_day"] != report_day.isoformat():
        return "UNKNOWN"
    if not isinstance(approval["report_zone"], str) or capture["report_zone"] != approval["report_zone"]:
        return "UNKNOWN"
    zone = ZoneInfo(approval["report_zone"])
    day_end = datetime.combine(report_day + timedelta(days=1), datetime.min.time(), tzinfo=zone)
    if day_end > instant(capture["captured_at"]) or (instant(approval["review_at"]) - day_end).total_seconds() > window:
        return "UNKNOWN"
    observed = record['requests']
    approved = approval["expected"]
    if type(observed) is not int or type(approved) is not int:
        return "UNKNOWN"
    if observed < 0 or approved < 0:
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
# HTH Guide Excerpt: end monitor-sendgrid-4-1-daily-requests

#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: monday-4.1
#   guide: https://howtoharden.com/guides/monday/#monday/tm-4-1/monitor-monday-4-1-audit-action
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent approval and a minimized local capture
# Source (reviewed 2026-12-05): https://support.monday.com/hc/en-us/articles/4406042650002-Audit-Log-API
# HTH Guide Excerpt: begin monitor-monday-4-1-audit-action
"""Match the account, actor and timestamp of a known audit event to its expected action.

Pass the independent approval JSON file as the sole argument. Supply the capture
on stdin with tenant, source_url, http_status, current_for_review and response.
Use opaque IDs for scope. The capture owner confirms provenance, scope and time
before setting current_for_review to true. For source_url retain the canonical
resource URL and the scope parameters shown in the synthetic fixture. Drop
pagination and field selection after confirming what the capture covers.
Example inputs: tests/fixtures/threat-control-monday.json under
monitor-monday-4-1-audit-action.
Omit credentials, headers, names and content. Output covers this observation only.
"""
import json
import re
import sys
from datetime import datetime


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result


def select_one(rows, predicate):
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("invalid records")
    matches = [row for row in rows if predicate(row)]
    if len(matches) != 1:
        raise ValueError("missing or ambiguous record")
    return matches[0]


def integer(value):
    if type(value) is not int or value < 1:
        raise ValueError("invalid identifier")
    return str(value)


def instant(value):
    if not isinstance(value, str):
        raise ValueError("missing timestamp")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.utcoffset() is None:
        raise ValueError("missing time zone")
    return result


def text_value(value):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError("missing value")
    return value


def assess(approval, capture):
    tenant = approval["tenant"]
    subject = approval["subject"]
    if not all(isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_.:#@+-]{1,180}", v) for v in (tenant, subject)):
        return "UNKNOWN"
    if capture.get("current_for_review") is not True or capture.get("tenant") != tenant:
        return "UNKNOWN"
    if type(capture.get("http_status")) is not int or capture["http_status"] != 200:
        return "UNKNOWN"
    if capture.get("source_url") != f"https://{approval['domain']}.monday.com/audit-api/get-logs":
        return "UNKNOWN"
    response = capture["response"]
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", approval["domain"]):
        return "UNKNOWN"
    at = instant(approval["at"])
    row = select_one(response["data"], lambda event: integer(event["account_id"]) == tenant
                     and integer(event["user_id"]) == subject and instant(event["timestamp"]) == at)
    return "PASS" if text_value(row["event"]) == text_value(approval["expected"]) else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected an approval file")
    with open(sys.argv[1], encoding="utf-8") as source:
        approval = json.load(source, object_pairs_hook=unique_fields)
    capture = json.load(sys.stdin, object_pairs_hook=unique_fields)
    verdict = assess(approval, capture)
except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-monday-4-1-audit-action

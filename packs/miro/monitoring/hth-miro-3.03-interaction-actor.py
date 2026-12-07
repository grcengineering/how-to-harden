#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: miro-3.3
#   guide: https://howtoharden.com/guides/miro/#miro/tm-3-3/monitor-miro-3-3-interaction-actor
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent approval and a minimized local capture
# Source (reviewed 2026-12-05): https://developers.miro.com/reference/enterprise-get-ai-interaction-logs
# HTH Guide Excerpt: begin monitor-miro-3-3-interaction-actor
"""Compare the actor of one known human AI input with its approval.
Supply only id, createdAt, eventType, actor type and actor id per record.

Pass the independent approval JSON file as the sole argument. Supply the capture
on stdin with tenant, source_url, http_status, current_for_review and response.
Use opaque IDs for scope. The capture owner confirms provenance, scope and time
before setting current_for_review to true. For source_url retain the canonical
resource URL and the scope parameters shown in the synthetic fixture. Drop
pagination and field selection after confirming what the capture covers.
Example inputs: tests/fixtures/threat-control-miro.json under
monitor-miro-3-3-interaction-actor.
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
    if capture.get("source_url") != f"https://api.miro.com/v2/orgs/{tenant}/ai-interaction-logs":
        return "UNKNOWN"
    response = capture["response"]
    rows = response["data"]
    for row in rows:
        if set(row) != {"id", "createdAt", "eventType", "actor"} or set(row["actor"]) != {"type", "id"}:
            return "UNKNOWN"
    event = select_one(rows, lambda row: row["id"] == subject)
    if event["eventType"] != "input" or event["actor"]["type"] != "user":
        return "UNKNOWN"
    if instant(event["createdAt"]) != instant(approval["at"]):
        return "UNKNOWN"
    return "PASS" if text_value(event["actor"]["id"]) == text_value(approval["actor"]) else "FAIL"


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
# HTH Guide Excerpt: end monitor-miro-3-3-interaction-actor

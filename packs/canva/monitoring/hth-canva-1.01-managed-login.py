#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: canva-1.1
#   guide: https://howtoharden.com/guides/canva/#canva/tm-1-1/monitor-canva-1-1-managed-login
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://www.canva.dev/docs/audit-logs/actions/users/
# HTH Guide Excerpt: begin monitor-canva-1-1-managed-login
"""Review managed login for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-canva.json, entry monitor-canva-1-1-managed-login.
The reviewer binds tenant, subject, canonical source and review time. Use only
the vendor fields in the fixture. Drop content, raw headers and credential values.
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
    if capture["artifact"] != 'Canva organization audit event' or approval["artifact"] != capture["artifact"]:
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    response = capture["response"]
    if response["id"] != subject or response["actor"]["organization"]["id"] != tenant:
        return "UNKNOWN"
    timestamp = response["timestamp"]
    if type(timestamp) is not int or not 0 <= instant(capture["captured_at"]).timestamp() - timestamp / 1000 <= window:
        return "UNKNOWN"
    if response["outcome"]["result"] != "PERMITTED":
        return "UNKNOWN"
    if response["actor"]["type"] != "USER" or response["actor"]["user"]["id"] != approval["expected"]["user"]:
        return "UNKNOWN"
    action = response["action"]
    methods = ("PASSWORD", "ONE_TIME_PASSWORD", "MULTI_FACTOR_AUTHENTICATION", "OAUTH", "SAML", "PASSKEY", "OTHER", "LEARNING_TOOLS_INTEROPERABILITY")
    if action["type"] != "LOGIN" or action["login_type"] not in methods or approval["expected"]["method"] != "SAML":
        return "UNKNOWN"
    return "PASS" if action["login_type"] == "SAML" else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-canva-1-1-managed-login

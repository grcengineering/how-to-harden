#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: wrike-2.1
#   guide: https://howtoharden.com/guides/wrike/#wrike/tm-2-1/monitor-wrike-2-1-caller-profile
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://developers.wrike.com/reference/getcontactsempty
# HTH Guide Excerpt: begin monitor-wrike-2-1-caller-profile
"""Review caller profile for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-wrike.json, entry monitor-wrike-2-1-caller-profile.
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
    if type(capture["http_status"]) is not int or capture["http_status"] != 200:
        return "UNKNOWN"
    if capture["source_url"] != 'https://www.wrike.com/api/v4/contacts?me=true':
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    response = capture["response"]
    contacts = response["data"]
    if response["kind"] != "contacts" or not isinstance(contacts, list) or len(contacts) != 1:
        return "UNKNOWN"
    caller = contacts[0]
    if caller["me"] is not True or caller["id"] != subject:
        return "UNKNOWN"
    profiles = [p for p in caller["profiles"] if p["accountId"] == tenant]
    if len(profiles) != 1:
        return "UNKNOWN"
    keys = ("admin", "owner", "external")
    observed = {k: profiles[0][k] for k in keys}
    expected = approval["expected"]
    if set(expected) != set(keys) or not all(type(v[k]) is bool for k in keys for v in (observed, expected)):
        return "UNKNOWN"
    return "PASS" if observed == expected else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-wrike-2-1-caller-profile

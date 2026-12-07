#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: adobe-acrobat-sign-1.1
#   guide: https://howtoharden.com/guides/adobe-acrobat-sign/#adobe-acrobat-sign/tm-1-1/monitor-adobe-acrobat-sign-1-1-group-authority
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://learn.microsoft.com/en-us/connectors/adobesign/#usergroupinfov6
# HTH Guide Excerpt: begin monitor-adobe-acrobat-sign-1-1-group-authority
"""Review group authority for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-adobe-acrobat-sign.json, entry monitor-adobe-acrobat-sign-1-1-group-authority.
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
    if capture["artifact"] != 'Adobe Acrobat Sign connector GetAllUserGroups result' or approval["artifact"] != capture["artifact"]:
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    response = capture["response"]
    if capture["request_parameters"] != {"userId": subject} or subject == "me":
        return "UNKNOWN"
    expected = approval["expected"]
    if type(expected["group"]) is not str or not expected["group"].strip():
        return "UNKNOWN"
    rows = [r for r in response["groupInfoList"] if r["id"] == expected["group"]]
    if len(rows) != 1:
        return "UNKNOWN"
    observed = rows[0]["isGroupAdmin"]
    if type(observed) is not bool or type(expected["admin"]) is not bool:
        return "UNKNOWN"
    return "PASS" if observed == expected["admin"] else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-adobe-acrobat-sign-1-1-group-authority

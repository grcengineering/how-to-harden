#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: adobe-acrobat-sign-1.2
#   guide: https://howtoharden.com/guides/adobe-acrobat-sign/#adobe-acrobat-sign/tm-1-2/monitor-adobe-acrobat-sign-1-2-recipient-method
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://developer.adobe.com/acrobat-sign/docs/overview/acrobat_sign_events/webhookpayloadoverview
# HTH Guide Excerpt: begin monitor-adobe-acrobat-sign-1-2-recipient-method
"""Review recipient method for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-adobe-acrobat-sign.json, entry monitor-adobe-acrobat-sign-1-2-recipient-method.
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
    if capture["artifact"] != 'Acrobat Sign trusted delivery archive' or approval["artifact"] != capture["artifact"]:
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    response = capture["response"]
    agreement = response["agreement"]
    expected = approval["expected"]
    if response["event"] != "AGREEMENT_CREATED" or agreement["id"] != subject:
        return "UNKNOWN"
    if not 0 <= (instant(capture["captured_at"]) - instant(response["eventDate"])).total_seconds() <= window:
        return "UNKNOWN"
    member = expected["member"]
    if type(member) is not str or not member.strip():
        return "UNKNOWN"
    rows = [m for group in agreement["participantSetsInfo"]["participantSets"] if group["role"] == "SIGNER" for m in group["memberInfos"] if m["id"] == member]
    if len(rows) != 1:
        return "UNKNOWN"
    actual = rows[0]["securityOption"]["authenticationMethod"]
    methods = ("ADOBE_SIGN","NONE")
    if actual not in methods or expected["method"] not in methods:
        return "UNKNOWN"
    return "PASS" if actual == expected["method"] else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-adobe-acrobat-sign-1-2-recipient-method

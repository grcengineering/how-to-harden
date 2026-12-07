#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: airtable-1.2
#   guide: https://howtoharden.com/guides/airtable/#airtable/tm-1-2/monitor-airtable-1-2-native-factor
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent approval and a minimized local capture
# Source (reviewed 2026-12-05): https://airtable.com/developers/web/api/get-user-by-id
# HTH Guide Excerpt: begin monitor-airtable-1-2-native-factor
"""Check the managed human’s isTwoFactorAuthEnabled flag. The administrator confirms the login route.

Pass the independent approval JSON file as the sole argument. Supply the capture
on stdin with tenant, source_url, http_status, current_for_review and response.
Use opaque IDs for scope. The capture owner confirms provenance, scope and time
before setting current_for_review to true. For source_url retain the canonical
resource URL and the scope parameters shown in the synthetic fixture. Drop
pagination and field selection after confirming what the capture covers.
Example inputs: tests/fixtures/threat-control-airtable.json under
monitor-airtable-1-2-native-factor.
Omit credentials, headers, names and content. Output covers this observation only.
"""
import json
import re
import sys


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result


def boolean(value):
    if type(value) is not bool:
        raise ValueError("missing boolean")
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
    if capture.get("source_url") != f"https://api.airtable.com/v0/meta/enterpriseAccounts/{tenant}/users/{subject}":
        return "UNKNOWN"
    response = capture["response"]
    if response["isAgentUser"] is not False:
        return "UNKNOWN"
    if response["id"] != subject or response["isManaged"] is not True or response["isServiceAccount"] is not False:
        return "UNKNOWN"
    if approval["login_route"] != "native" or response["isSsoRequired"] is not False:
        return "UNKNOWN"
    return "PASS" if boolean(response["isTwoFactorAuthEnabled"]) else "FAIL"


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
# HTH Guide Excerpt: end monitor-airtable-1-2-native-factor

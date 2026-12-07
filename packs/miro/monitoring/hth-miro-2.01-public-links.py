#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: miro-2.1
#   guide: https://howtoharden.com/guides/miro/#miro/tm-2-1/monitor-miro-2-1-public-links
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent approval and a minimized local capture
# Source (reviewed 2026-12-05): https://developers.miro.com/reference/enterprise-get-team-settings
# HTH Guide Excerpt: begin monitor-miro-2-1-public-links
"""Check the selected team’s sharingViaPublicLink setting against its independently approved value.

Pass the independent approval JSON file as the sole argument. Supply the capture
on stdin with tenant, source_url, http_status, current_for_review and response.
Use opaque IDs for scope. The capture owner confirms provenance, scope and time
before setting current_for_review to true. For source_url retain the canonical
resource URL and the scope parameters shown in the synthetic fixture. Drop
pagination and field selection after confirming what the capture covers.
Example inputs: tests/fixtures/threat-control-miro.json under
monitor-miro-2-1-public-links.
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


def choice(value, allowed):
    if not isinstance(value, str) or value not in allowed:
        raise ValueError("unsupported value")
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
    if capture.get("source_url") != f"https://api.miro.com/v2/orgs/{tenant}/teams/{subject}/settings":
        return "UNKNOWN"
    response = capture["response"]
    if response["teamId"] != subject or response["organizationId"] != tenant:
        return "UNKNOWN"
    choices = ["not_allowed","allowed","allowed_with_editing"]
    return "PASS" if choice(response["teamSharingPolicySettings"]["sharingViaPublicLink"], choices) == choice(approval["expected"], choices) else "FAIL"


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
# HTH Guide Excerpt: end monitor-miro-2-1-public-links

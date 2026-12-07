#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: linear-1.2
#   guide: https://howtoharden.com/guides/linear/#linear/tm-1-2/monitor-linear-1-2-login-methods
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent approval and a minimized local capture
# Source (reviewed 2026-12-05): https://raw.githubusercontent.com/linear/linear/master/packages/sdk/src/schema.graphql
# HTH Guide Excerpt: begin monitor-linear-1-2-login-methods
"""Compare allowed authentication services with an independently approved restricted set.

Pass the independent approval JSON file as the sole argument. Supply the capture
on stdin with tenant, source_url, http_status, current_for_review and response.
Use opaque IDs for scope. The capture owner confirms provenance, scope and time
before setting current_for_review to true. For source_url retain the canonical
resource URL and the scope parameters shown in the synthetic fixture. Drop
pagination and field selection after confirming what the capture covers.
Example inputs: tests/fixtures/threat-control-linear.json under
monitor-linear-1-2-login-methods.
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


def strings(values):
    if not isinstance(values, list) or not all(isinstance(v, str) and v and v == v.strip() for v in values):
        raise ValueError("invalid list")
    if len(set(values)) != len(values):
        raise ValueError("duplicate list entry")
    return set(values)


def assess(approval, capture):
    tenant = approval["tenant"]
    subject = approval["subject"]
    if not all(isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_.:#@+-]{1,180}", v) for v in (tenant, subject)):
        return "UNKNOWN"
    if capture.get("current_for_review") is not True or capture.get("tenant") != tenant:
        return "UNKNOWN"
    if type(capture.get("http_status")) is not int or capture["http_status"] != 200:
        return "UNKNOWN"
    if capture.get("source_url") != "https://api.linear.app/graphql":
        return "UNKNOWN"
    response = capture["response"]
    if "errors" in response:
        return "UNKNOWN"
    data = response["data"]
    org = data["organization"]
    if org["id"] != tenant:
        return "UNKNOWN"
    if subject != tenant:
        return "UNKNOWN"
    approved = strings(approval["services"])
    if not approved:
        return "UNKNOWN"
    return "PASS" if strings(org["authSettings"]["allowedAuthServices"]) == approved else "FAIL"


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
# HTH Guide Excerpt: end monitor-linear-1-2-login-methods

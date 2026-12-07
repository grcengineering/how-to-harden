#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: clickup-3.1
#   guide: https://howtoharden.com/guides/clickup/#clickup/tm-3-1/monitor-clickup-3-1-authorized-workspaces
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent approval and a minimized local capture
# Source (reviewed 2026-12-05): https://developer.clickup.com/reference/getauthorizedteams
# HTH Guide Excerpt: begin monitor-clickup-3-1-authorized-workspaces
"""Compare all workspaces returned for the selected OAuth grant to its approved set.
The capture owner records the grant reference separately from the token.

Pass the independent approval JSON file as the sole argument. Supply the capture
on stdin with tenant, source_url, http_status, current_for_review and response.
Use opaque IDs for scope. The capture owner confirms provenance, scope and time
before setting current_for_review to true. For source_url retain the canonical
resource URL and the scope parameters shown in the synthetic fixture. Drop
pagination and field selection after confirming what the capture covers.
Example inputs: tests/fixtures/threat-control-clickup.json under
monitor-clickup-3-1-authorized-workspaces.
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
    if capture.get("source_url") != "https://api.clickup.com/api/v2/team":
        return "UNKNOWN"
    response = capture["response"]
    if capture["authorization_ref"] != subject or capture["authorization_kind"] != "oauth":
        return "UNKNOWN"
    expected = strings(approval["workspaces"])
    if tenant not in expected:
        return "UNKNOWN"
    rows = response["teams"]
    if not isinstance(rows, list):
        return "UNKNOWN"
    observed = strings([row["id"] for row in rows])
    return "PASS" if observed == expected else "FAIL"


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
# HTH Guide Excerpt: end monitor-clickup-3-1-authorized-workspaces

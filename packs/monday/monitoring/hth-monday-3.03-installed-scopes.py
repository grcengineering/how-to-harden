#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: monday-3.3
#   guide: https://howtoharden.com/guides/monday/#monday/tm-3-3/monitor-monday-3-3-installed-scopes
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent approval and a minimized local capture
# Source (reviewed 2026-12-05): https://developer.monday.com/api-reference/reference/app-installs
# HTH Guide Excerpt: begin monitor-monday-3-3-installed-scopes
"""For an app with an authorized app collaborator, compare the account installation’s approved scopes to its independent register. Other installed apps need separate review.

Pass the independent approval JSON file as the sole argument. Supply the capture
on stdin with tenant, source_url, http_status, current_for_review and response.
Use opaque IDs for scope. The capture owner confirms provenance, scope and time
before setting current_for_review to true. For source_url retain the canonical
resource URL and the scope parameters shown in the synthetic fixture. Drop
pagination and field selection after confirming what the capture covers.
Example inputs: tests/fixtures/threat-control-monday.json under
monitor-monday-3-3-installed-scopes.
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


def assess(approval, capture):
    tenant = approval["tenant"]
    subject = approval["subject"]
    if not all(isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_.:#@+-]{1,180}", v) for v in (tenant, subject)):
        return "UNKNOWN"
    if capture.get("current_for_review") is not True or capture.get("tenant") != tenant:
        return "UNKNOWN"
    if type(capture.get("http_status")) is not int or capture["http_status"] != 200:
        return "UNKNOWN"
    if capture.get("source_url") != "https://api.monday.com/v2":
        return "UNKNOWN"
    response = capture["response"]
    if "errors" in response:
        return "UNKNOWN"
    rows = response["data"]["app_installs"]
    row = select_one(rows, lambda item: integer(item["app_id"]) == subject
                     and integer(item["app_install_account"]["id"]) == tenant)
    approved = strings(approval["scopes"])
    if not approved:
        return "UNKNOWN"
    return "PASS" if strings(row["permissions"]["approved_scopes"]) == approved else "FAIL"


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
# HTH Guide Excerpt: end monitor-monday-3-3-installed-scopes

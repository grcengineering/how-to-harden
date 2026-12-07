#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: grafana-cloud-1.3
#   guide: https://howtoharden.com/guides/grafana-cloud/#grafana-cloud/tm-1-3/monitor-grafana-cloud-1-3-stack-viewer
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, approved target and minimized local capture
# Source (reviewed 2026-12-05): https://grafana.com/docs/grafana-cloud/learn-and-build/developer-resources/api-reference/http-api/api-legacy/serviceaccount/
# HTH Guide Excerpt: begin monitor-grafana-cloud-1-3-stack-viewer
"""Arguments: approved grafana.net stack label, organization ID, service account ID.
Use only for a service account independently approved as an active basic Viewer.
Keep id, orgId, role and isDisabled from a successful serviceaccounts:read response.
Additional RBAC, token ownership and effective application access require review.

Supply JSON on stdin with source_url, response and current_for_review. Set the
last field to true only after confirming provenance, successful capture and
freshness for this review. Never include secrets, headers or raw personal data.
"""
import json
import re
import sys


def assess(capture, stack, organization, account):
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", stack):
        return "UNKNOWN"
    if not all(re.fullmatch(r"[1-9][0-9]*", value) for value in (organization, account)):
        return "UNKNOWN"
    if capture.get("source_url") != f"https://{stack}.grafana.net/api/serviceaccounts/{account}":
        return "UNKNOWN"
    response = capture["response"]
    for key, expected in (("id", account), ("orgId", organization)):
        if type(response.get(key)) is not int or str(response[key]) != expected:
            return "UNKNOWN"
    role, disabled = response.get("role"), response.get("isDisabled")
    if role not in {"None", "Viewer", "Editor", "Admin"} or type(disabled) is not bool:
        return "UNKNOWN"
    return "PASS" if role == "Viewer" and not disabled else "FAIL"


def unique_fields(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError("duplicate field")
    return record


try:
    capture = json.load(sys.stdin, object_pairs_hook=unique_fields)
    if capture.get("current_for_review") is True:
        verdict = assess(capture, *sys.argv[1:])
    else:
        verdict = "UNKNOWN"
except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-grafana-cloud-1-3-stack-viewer

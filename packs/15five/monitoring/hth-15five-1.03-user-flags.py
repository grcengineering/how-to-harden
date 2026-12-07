#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: 15five-1.3
#   guide: https://howtoharden.com/guides/15five/#15five/tm-1-3/monitor-15five-1-3-user-flags
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, minimized local JSON capture and independent approval
# Source (reviewed 2026-12-05): https://my.15five.com/api/public/coreapi/
# HTH Guide Excerpt: begin monitor-15five-1-3-user-flags
"""Arguments: approved company subdomain, user ID, expected active and admin flags (true/false).
Supply source_url and user containing only id, is_active and is_company_admin.
Use the account-specific origin of an existing capture; a shared my.15five.com URL
cannot bind the response to one company.
Set current_for_review to true only after verifying provenance and capture time
against the current review window. Omit credentials, headers and personal content.
"""
import json
import re
import sys


def assess(capture, company, user_id, active, admin):
    if company == "my" or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", company):
        return "UNKNOWN"
    if not re.fullmatch(r"[1-9][0-9]*", user_id) or active not in {"true", "false"} or admin not in {"true", "false"}:
        return "UNKNOWN"
    if capture.get("source_url") != f"https://{company}.15five.com/api/public/user/{user_id}/":
        return "UNKNOWN"
    user = capture["user"]
    if type(user.get("id")) is not int or str(user["id"]) != user_id:
        return "UNKNOWN"
    if any(type(user.get(key)) is not bool for key in ("is_active", "is_company_admin")):
        return "UNKNOWN"
    observed = (user["is_active"], user["is_company_admin"])
    return "PASS" if observed == (active == "true", admin == "true") else "FAIL"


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
# HTH Guide Excerpt: end monitor-15five-1-3-user-flags

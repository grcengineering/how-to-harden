#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: aha-roadmaps-3.1
#   guide: https://howtoharden.com/guides/aha-roadmaps/#aha-roadmaps/tm-3-1/monitor-aha-roadmaps-3-1-account-roster
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, minimized local JSON capture and independent approval
# Source (reviewed 2026-12-05): https://www.aha.io/api/resources/users/list_users
# HTH Guide Excerpt: begin monitor-aha-roadmaps-3-1-account-roster
"""Argument: approved account subdomain. Supply approved_ids from the access owner,
pages from an existing account-wide unfiltered GET /api/v1/users, and the source_url
of that collection (without pagination parameters). Preserve each response's users[].id
and pagination. Set unfiltered_account_inventory to true only after confirming that
the original requests had no search filters and the caller had full inventory visibility.
An empty or incomplete roster supplies insufficient evidence.
Set current_for_review to true only after verifying provenance and capture time
against the current review window. Omit credentials, headers and personal content.
"""
import json
import re
import sys


def assess(capture, subdomain):
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", subdomain):
        return "UNKNOWN"
    if capture.get("source_url") != f"https://{subdomain}.aha.io/api/v1/users" or capture.get("unfiltered_account_inventory") is not True:
        return "UNKNOWN"
    approved = capture.get("approved_ids")
    pages = capture.get("pages")
    if not isinstance(approved, list) or not approved or not isinstance(pages, list) or not pages:
        return "UNKNOWN"
    if not all(isinstance(value, str) and value.strip() for value in approved) or len(set(approved)) != len(approved):
        return "UNKNOWN"
    observed = set()
    expected_count = None
    for number, page in enumerate(pages, 1):
        meta = page["pagination"]
        if any(type(meta.get(k)) is not int for k in ("current_page", "total_pages", "total_records")):
            return "UNKNOWN"
        if meta["current_page"] != number or meta["total_pages"] != len(pages):
            return "UNKNOWN"
        if expected_count is None:
            expected_count = meta["total_records"]
        if expected_count <= 0 or meta["total_records"] != expected_count:
            return "UNKNOWN"
        users = page["users"]
        if not isinstance(users, list) or not users:
            return "UNKNOWN"
        for user in users:
            value = user["id"]
            if not isinstance(value, str) or not value.strip() or value in observed:
                return "UNKNOWN"
            observed.add(value)
    if len(observed) != expected_count:
        return "UNKNOWN"
    return "PASS" if observed == set(approved) else "FAIL"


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
# HTH Guide Excerpt: end monitor-aha-roadmaps-3-1-account-roster

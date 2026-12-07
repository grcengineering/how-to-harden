#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: basecamp-1.2
#   guide: https://howtoharden.com/guides/basecamp/#basecamp/tm-1-2/monitor-basecamp-1-2-outsider-role
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, minimized local JSON capture and independent approval
# Source (reviewed 2026-12-05): https://raw.githubusercontent.com/basecamp/bc-api/master/sections/people.md
# HTH Guide Excerpt: begin monitor-basecamp-1-2-outsider-role
"""Arguments: expected account ID, person ID and approved classification (client or collaborator).
For a named nonprivileged outsider, supply source_url and person with id, personable_type,
admin, owner, employee and client from an existing account-scoped Get person response.
This does not check all outsiders, project access or other granular capabilities.
Set current_for_review to true only after verifying provenance and capture time
against the current review window. Omit credentials, headers and personal content.
"""
import json
import re
import sys


def assess(capture, account, person_id, classification):
    if not all(re.fullmatch(r"[1-9][0-9]*", value) for value in (account, person_id)):
        return "UNKNOWN"
    if classification not in {"client", "collaborator"}:
        return "UNKNOWN"
    if capture.get("source_url") != f"https://3.basecampapi.com/{account}/people/{person_id}.json":
        return "UNKNOWN"
    person = capture["person"]
    if type(person.get("id")) is not int or str(person["id"]) != person_id or person.get("personable_type") != "User":
        return "UNKNOWN"
    if any(type(person.get(key)) is not bool for key in ("admin", "owner", "employee", "client")):
        return "UNKNOWN"
    elevated = person["admin"] or person["owner"] or person["employee"]
    return "FAIL" if elevated or person["client"] != (classification == "client") else "PASS"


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
# HTH Guide Excerpt: end monitor-basecamp-1-2-outsider-role

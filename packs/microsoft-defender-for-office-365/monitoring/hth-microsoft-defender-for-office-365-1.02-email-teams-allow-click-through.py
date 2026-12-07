#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: microsoft-defender-for-office-365-1.2
#   guide: https://howtoharden.com/guides/microsoft-defender-for-office-365/#microsoft-defender-for-office-365/tm-1-2/monitor-microsoft-defender-for-office-365-1-2-email-teams-allow-click-through
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://learn.microsoft.com/en-us/defender-office-365/safe-links-policies-configure
# HTH Guide Excerpt: begin monitor-microsoft-defender-for-office-365-1-2-email-teams-allow-click-through
"""Compare the scoped Safe Links policy's EnableSafeLinksForEmail, EnableSafeLinksForTeams and AllowClickThrough values with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-microsoft-defender-for-office-365.json, entry monitor-microsoft-defender-for-office-365-1-2-email-teams-allow-click-through.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the scoped Safe Links policy's EnableSafeLinksForEmail,
EnableSafeLinksForTeams and AllowClickThrough values, retain only email, teams,
allow_click_through. Replace identities and resource identifiers with case-local
aliases.

Evidence limit: One Safe Links policy cannot establish coverage for attachments,
every client or all recipients.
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
    scope = ('tenant', 'parent', 'subject', 'case', 'custodian')
    if type(approval) is not dict or set(approval) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'review_at', 'max_age_seconds', 'expected')):
        return "UNKNOWN"
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != "The scoped Safe Links policy's EnableSafeLinksForEmail, EnableSafeLinksForTeams and AllowClickThrough values" or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('email', 'teams', 'allow_click_through')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['email'], expected['email']):
        if not (type(value) is bool):
            return "UNKNOWN"
    for value in (observed['teams'], expected['teams']):
        if not (type(value) is bool):
            return "UNKNOWN"
    for value in (observed['allow_click_through'], expected['allow_click_through']):
        if not (type(value) is bool):
            return "UNKNOWN"
    return "PASS" if observed == expected else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-microsoft-defender-for-office-365-1-2-email-teams-allow-click-through

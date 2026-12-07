#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: anthropic-claude-1.5
#   guide: https://howtoharden.com/guides/anthropic-claude/#anthropic-claude/tm-1-5/monitor-anthropic-claude-1-5-session-duration
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://support.claude.com/en/articles/13163631-configuring-session-security-settings
# HTH Guide Excerpt: begin monitor-anthropic-claude-1-5-session-duration
"""Compare Child organization shortened session length in seconds for an enabled finite policy with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-anthropic-claude.json, entry monitor-anthropic-claude-1-5-session-duration.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
Retain the organization kind and the enabled session duration, normalized from
days to seconds. Enterprise supports 1, 7, 14 or 28 days. Console supports 1, 3
or 7 days.

Evidence limit: Disabled, missing or unsupported durations are unknown. Cross-
organization membership can apply a shorter duration. A setting alone cannot
show that any existing session ended.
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
    if type(approval) is not dict or set(approval) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'review_at', 'max_age_seconds', 'expected', 'organization_kind')):
        return "UNKNOWN"
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'organization_kind')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'Child organization shortened session length in seconds for an enabled finite policy' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('seconds',)
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['seconds'], expected['seconds']):
        if not (type(value) is int and 0 <= value <= 2147483647):
            return "UNKNOWN"
    days = {"Enterprise": (1, 7, 14, 28), "Console": (1, 3, 7)}
    kind = approval["organization_kind"]
    if type(kind) is not str or kind not in days or capture["organization_kind"] != kind:
        return "UNKNOWN"
    allowed = {day * 86400 for day in days[kind]}
    if expected["seconds"] not in allowed or observed["seconds"] not in allowed:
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
# HTH Guide Excerpt: end monitor-anthropic-claude-1-5-session-duration

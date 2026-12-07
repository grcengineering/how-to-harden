#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: deepwiki-2.2
#   guide: https://howtoharden.com/guides/deepwiki/#deepwiki/tm-2-2/monitor-deepwiki-2-2-authenticated-devin-connected
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://docs.devin.ai/work-with-devin/devin-mcp
# HTH Guide Excerpt: begin monitor-deepwiki-2-2-authenticated-devin-connected
"""Compare the effective research client profile inventory for an authenticated Devin MCP connector, omitting headers and tokens with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-deepwiki.json, entry monitor-deepwiki-2-2-authenticated-devin-connected.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the effective research client profile inventory for an authenticated Devin
MCP connector, omitting headers and tokens, retain only
authenticated_devin_connected. Replace identities and resource identifiers with
case-local aliases.

Evidence limit: A static per-project file is incomplete if inherited connector
settings are unresolved.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'profile', 'inherited_entries_resolved')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'The effective research client profile inventory for an authenticated Devin MCP connector, omitting headers and tokens' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('authenticated_devin_connected',)
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['authenticated_devin_connected'], expected['authenticated_devin_connected']):
        if not (type(value) is bool):
            return "UNKNOWN"
    if expected['authenticated_devin_connected'] != False:
        return "UNKNOWN"
    if type(capture['profile']) is not str or capture['profile'] != 'public-research':
        return "UNKNOWN"
    if type(capture['inherited_entries_resolved']) is not bool or capture['inherited_entries_resolved'] != True:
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
# HTH Guide Excerpt: end monitor-deepwiki-2-2-authenticated-devin-connected

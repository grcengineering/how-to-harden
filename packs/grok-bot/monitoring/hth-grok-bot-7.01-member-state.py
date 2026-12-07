#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: grok-bot-7.1
#   guide: https://howtoharden.com/guides/grok-bot/#grok-bot/tm-7-1/monitor-grok-bot-7-1-member-state
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://cursor.com/docs/account/organizations/organization-admin-api#grok-bot-computers
# HTH Guide Excerpt: begin monitor-grok-bot-7-1-member-state
"""Compare the completed organization computer-data operation’s per-member items.state for exactly the authorized member and delete_vm_and_data operation with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-grok-bot.json, entry monitor-grok-bot-7-1-member-state.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the completed organization computer-data operation’s per-member items.state
for exactly the authorized member and delete_vm_and_data operation, retain only
member_state. Replace identities and resource identifiers with case-local
aliases.

Evidence limit: Running or queued items, aggregates without per-member results,
and a different operation kind are unknown. A final skipped or failed item
contradicts expected completion.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'operation_kind', 'single_member_item', 'completed_operation')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'The completed organization computer-data operation’s per-member items.state for exactly the authorized member and delete_vm_and_data operation' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('member_state',)
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['member_state'], expected['member_state']):
        if not (type(value) is str and value in ('succeeded', 'failed', 'skipped')):
            return "UNKNOWN"
    if expected["member_state"] != "succeeded":
        return "UNKNOWN"
    if type(capture['operation_kind']) is not str or capture['operation_kind'] != 'delete_vm_and_data':
        return "UNKNOWN"
    if type(capture['single_member_item']) is not bool or capture['single_member_item'] != True:
        return "UNKNOWN"
    if type(capture['completed_operation']) is not bool or capture['completed_operation'] != True:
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
# HTH Guide Excerpt: end monitor-grok-bot-7-1-member-state

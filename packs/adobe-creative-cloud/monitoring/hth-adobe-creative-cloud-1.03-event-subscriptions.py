#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: adobe-creative-cloud-1.3
#   guide: https://howtoharden.com/guides/adobe-creative-cloud/#adobe-creative-cloud/tm-1-3/monitor-adobe-creative-cloud-1-3-event-subscriptions
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://developer.adobe.com/events/docs/guides/using/contentlogs/contentlogs-setup
# HTH Guide Excerpt: begin monitor-adobe-creative-cloud-1-3-event-subscriptions
"""Compare Adobe I/O Creative Cloud Content Logs registration event type selection with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-adobe-creative-cloud.json, entry monitor-adobe-creative-cloud-1-3-event-subscriptions.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From an existing Creative Cloud Content Logs registration, retain only the
complete selected event-type aliases.

Evidence limit: An unreadable registration, different provider or unavailable
downstream receipt leaves coverage uncertain.
"""
import json
import sys
import re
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
    if capture["complete"] is not True or capture["source"] != 'Adobe I/O Creative Cloud Content Logs registration event type selection' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('event_types',)
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['event_types'], expected['event_types']):
        if not (isinstance(value, list) and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['event_types'] = set(observed['event_types'])
    expected['event_types'] = set(expected['event_types'])
    if not expected['event_types']:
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
# HTH Guide Excerpt: end monitor-adobe-creative-cloud-1-3-event-subscriptions

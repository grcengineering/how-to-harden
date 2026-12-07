#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: windows-11-6.1
#   guide: https://howtoharden.com/guides/windows-11/#windows-11/tm-6-1/monitor-windows-11-6-1-firewall-enabled-inbound-default
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-07): https://learn.microsoft.com/en-us/windows/security/operating-system-security/network-security/windows-firewall/configure-with-command-line
# HTH Guide Excerpt: begin monitor-windows-11-6-1-firewall-enabled-inbound-default
"""Compare the active effective Windows Firewall profile's enablement and default inbound action with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-windows-11.json, entry monitor-windows-11-6-1-firewall-enabled-inbound-default.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the active effective Windows Firewall profile's enablement and default
inbound action, retain only firewall_enabled, inbound_default. Replace
identities and resource identifiers with case-local aliases.

Evidence limit: A single profile cannot attest the others or individual allow
exceptions.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'build_and_edition_verified', 'applicable_hardware_and_scope')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != "The active effective Windows Firewall profile's enablement and default inbound action" or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('firewall_enabled', 'inbound_default')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['firewall_enabled'], expected['firewall_enabled']):
        if not (type(value) is bool):
            return "UNKNOWN"
    for value in (observed['inbound_default'], expected['inbound_default']):
        if not (type(value) is str and value in ('block', 'allow')):
            return "UNKNOWN"
    if type(capture['build_and_edition_verified']) is not bool or capture['build_and_edition_verified'] != True:
        return "UNKNOWN"
    if type(capture['applicable_hardware_and_scope']) is not bool or capture['applicable_hardware_and_scope'] != True:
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
# HTH Guide Excerpt: end monitor-windows-11-6-1-firewall-enabled-inbound-default

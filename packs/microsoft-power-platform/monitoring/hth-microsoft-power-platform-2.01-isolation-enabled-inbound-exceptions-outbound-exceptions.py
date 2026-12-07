#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: microsoft-power-platform-2.1
#   guide: https://howtoharden.com/guides/microsoft-power-platform/#microsoft-power-platform/tm-2-1/monitor-microsoft-power-platform-2-1-isolation-enabled-inbound-exceptions-outbound-exceptions
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://learn.microsoft.com/en-us/power-platform/admin/cross-tenant-restrictions
# HTH Guide Excerpt: begin monitor-microsoft-power-platform-2-1-isolation-enabled-inbound-exceptions-outbound-exceptions
"""Compare the tenant isolation switch and both complete directional exception lists using the reserved alias ALL_TENANTS for a wildcard with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-microsoft-power-platform.json, entry monitor-microsoft-power-platform-2-1-isolation-enabled-inbound-exceptions-outbound-exceptions.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the tenant isolation switch and both complete directional exception lists
using the reserved alias ALL_TENANTS for a wildcard, retain only
isolation_enabled, inbound_exceptions, outbound_exceptions. Replace identities
and resource identifiers with case-local aliases.

Evidence limit: A wildcard permits all tenants in its direction. Microsoft
documents an Azure DevOps connector enforcement issue.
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
    if capture["complete"] is not True or capture["source"] != 'The tenant isolation switch and both complete directional exception lists using the reserved alias ALL_TENANTS for a wildcard' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('isolation_enabled', 'inbound_exceptions', 'outbound_exceptions')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['isolation_enabled'], expected['isolation_enabled']):
        if not (type(value) is bool):
            return "UNKNOWN"
    for value in (observed['inbound_exceptions'], expected['inbound_exceptions']):
        if not (isinstance(value, list) and len(value) <= 256 and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['inbound_exceptions'] = set(observed['inbound_exceptions'])
    expected['inbound_exceptions'] = set(expected['inbound_exceptions'])
    for value in (observed['outbound_exceptions'], expected['outbound_exceptions']):
        if not (isinstance(value, list) and len(value) <= 256 and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['outbound_exceptions'] = set(observed['outbound_exceptions'])
    expected['outbound_exceptions'] = set(expected['outbound_exceptions'])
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
# HTH Guide Excerpt: end monitor-microsoft-power-platform-2-1-isolation-enabled-inbound-exceptions-outbound-exceptions

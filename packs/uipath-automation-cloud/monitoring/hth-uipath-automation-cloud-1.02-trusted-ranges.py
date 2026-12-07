#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: uipath-automation-cloud-1.2
#   guide: https://howtoharden.com/guides/uipath-automation-cloud/#uipath-automation-cloud/tm-1-2/monitor-uipath-automation-cloud-1-2-trusted-ranges
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-07): https://docs.uipath.com/automation-cloud/automation-cloud/latest/admin-guide/restricting-access-by-ip
# HTH Guide Excerpt: begin monitor-uipath-automation-cloud-1-2-trusted-ranges
"""Compare the complete approved case-local CIDR aliases in one eligible organization's enabled IP restriction with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-uipath-automation-cloud.json, entry monitor-uipath-automation-cloud-1-2-trusted-ranges.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the complete approved case-local CIDR aliases in one eligible
organization's enabled IP restriction, retain only trusted_ranges. Replace
identities and resource identifiers with case-local aliases.

Evidence limit: An inactive restriction or unresolved proxy egress makes a
configured range list insufficient.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'entitled', 'access_mode', 'cidr_alias_mapping_complete')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != "The complete approved case-local CIDR aliases in one eligible organization's enabled IP restriction" or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('trusted_ranges',)
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['trusted_ranges'], expected['trusted_ranges']):
        if not (isinstance(value, list) and len(value) <= 256 and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['trusted_ranges'] = set(observed['trusted_ranges'])
    expected['trusted_ranges'] = set(expected['trusted_ranges'])
    if type(capture['entitled']) is not bool or capture['entitled'] != True:
        return "UNKNOWN"
    if type(capture['access_mode']) is not str or capture['access_mode'] != 'trusted-IPs-only':
        return "UNKNOWN"
    if type(capture['cidr_alias_mapping_complete']) is not bool or capture['cidr_alias_mapping_complete'] != True:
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
# HTH Guide Excerpt: end monitor-uipath-automation-cloud-1-2-trusted-ranges

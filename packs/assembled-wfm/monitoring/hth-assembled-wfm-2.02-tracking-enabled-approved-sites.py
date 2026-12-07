#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: assembled-wfm-2.2
#   guide: https://howtoharden.com/guides/assembled-wfm/#assembled-wfm/tm-2-2/monitor-assembled-wfm-2-2-tracking-enabled-approved-sites
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://support.assembled.com/hc/en-us/articles/42088963628045-Website-tracking-with-the-Assembled-Chrome-extension
# HTH Guide Excerpt: begin monitor-assembled-wfm-2-2-tracking-enabled-approved-sites
"""Compare the extension's Track approved websites toggle and complete approved website list, with distinct subdomains mapped to aliases with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-assembled-wfm.json, entry monitor-assembled-wfm-2-2-tracking-enabled-approved-sites.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From the extension's Track approved websites toggle and complete approved
website list, with distinct subdomains mapped to aliases, retain only
tracking_enabled, approved_sites. Replace identities and resource identifiers
with case-local aliases.

Evidence limit: A website list cannot establish client rollout. Raw URLs, paths
and worker activity are excluded.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'client')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != "The extension's Track approved websites toggle and complete approved website list, with distinct subdomains mapped to aliases" or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('tracking_enabled', 'approved_sites')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['tracking_enabled'], expected['tracking_enabled']):
        if not (type(value) is bool):
            return "UNKNOWN"
    for value in (observed['approved_sites'], expected['approved_sites']):
        if not (isinstance(value, list) and len(value) <= 256 and all(type(v) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.:-]{0,127}", v) for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['approved_sites'] = set(observed['approved_sites'])
    expected['approved_sites'] = set(expected['approved_sites'])
    if type(capture['client']) is not str or capture['client'] != 'Assembled-Chrome-extension':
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
# HTH Guide Excerpt: end monitor-assembled-wfm-2-2-tracking-enabled-approved-sites

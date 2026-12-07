#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: deepwiki-2.1
#   guide: https://howtoharden.com/guides/deepwiki/#deepwiki/tm-2-1/monitor-deepwiki-2-1-remote-url-headers-present
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://docs.devin.ai/work-with-devin/deepwiki-mcp
# HTH Guide Excerpt: begin monitor-deepwiki-2-1-remote-url-headers-present
"""Compare one resolved remote MCP server entry retaining only the exact documented connector URL or the redaction other for an unrecognized destination, plus presence of request headers, with values discarded with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-deepwiki.json, entry monitor-deepwiki-2-1-remote-url-headers-present.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From one resolved remote MCP server entry retaining only the exact documented
connector URL or the redaction other for an unrecognized destination, plus
presence of request headers, with values discarded, retain only remote_url,
headers_present. Replace identities and resource identifiers with case-local
aliases.

Evidence limit: Do not infer the destination from its display name. Unresolved
environment substitutions or a local command make the projection unknown.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'transport', 'url_resolved')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'One resolved remote MCP server entry retaining only the exact documented connector URL or the redaction other for an unrecognized destination, plus presence of request headers, with values discarded' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('remote_url', 'headers_present')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['remote_url'], expected['remote_url']):
        if not (type(value) is str and value in ('https://mcp.deepwiki.com/mcp', 'https://mcp.devin.ai/mcp', 'https://mcp.deepwiki.com/sse', 'other')):
            return "UNKNOWN"
    for value in (observed['headers_present'], expected['headers_present']):
        if not (type(value) is bool):
            return "UNKNOWN"
    if expected != {"remote_url":"https://mcp.deepwiki.com/mcp","headers_present":False}:
        return "UNKNOWN"
    if type(capture['transport']) is not str or capture['transport'] != 'remote':
        return "UNKNOWN"
    if type(capture['url_resolved']) is not bool or capture['url_resolved'] != True:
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
# HTH Guide Excerpt: end monitor-deepwiki-2-1-remote-url-headers-present

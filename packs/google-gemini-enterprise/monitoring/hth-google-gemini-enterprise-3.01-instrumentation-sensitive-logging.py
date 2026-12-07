#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: google-gemini-enterprise-3.1
#   guide: https://howtoharden.com/guides/google-gemini-enterprise/#google-gemini-enterprise/tm-3-1/monitor-google-gemini-enterprise-3-1-instrumentation-sensitive-logging
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-06): https://docs.cloud.google.com/gemini/enterprise/docs/manage-observability-settings
# HTH Guide Excerpt: begin monitor-google-gemini-enterprise-3-1-instrumentation-sensitive-logging
"""Compare admin API Core Assistant app-level observabilityConfig.observabilityEnabled and sensitiveLoggingEnabled from the identified engine with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-google-gemini-enterprise.json, entry monitor-google-gemini-enterprise-3-1-instrumentation-sensitive-logging.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
From admin API Core Assistant app-level observabilityConfig.observabilityEnabled
and sensitiveLoggingEnabled from the identified engine, retain only
instrumentation, sensitive_logging. Replace identities and resource identifiers
with case-local aliases.

Evidence limit: An omitted field, different region, or separate agent record
cannot establish this Core Assistant observation.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'http_status', 'assistant_scope')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'Admin API Core Assistant app-level observabilityConfig.observabilityEnabled and sensitiveLoggingEnabled from the identified engine' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('instrumentation', 'sensitive_logging')
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    if type(capture["http_status"]) is not int or capture["http_status"] != 200:
        return "UNKNOWN"
    for value in (observed['instrumentation'], expected['instrumentation']):
        if not (type(value) is bool):
            return "UNKNOWN"
    for value in (observed['sensitive_logging'], expected['sensitive_logging']):
        if not (type(value) is bool):
            return "UNKNOWN"
    if type(capture['assistant_scope']) is not str or capture['assistant_scope'] != 'core':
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
# HTH Guide Excerpt: end monitor-google-gemini-enterprise-3-1-instrumentation-sensitive-logging

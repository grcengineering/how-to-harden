#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: redis-cloud-1.2
#   guide: https://howtoharden.com/guides/redis-cloud/#redis-cloud/tm-1-2/monitor-redis-cloud-1-2-database-networks
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://redis.io/docs/latest/operate/rc/security/cidr-whitelist/
# HTH Guide Excerpt: begin monitor-redis-cloud-1-2-database-networks
"""Compare Database CIDR allow list IPv4-only case with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-redis-cloud.json, entry monitor-redis-cloud-1-2-database-networks.
A custodian projects one existing record into the named fields. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
A verdict covers this observation at the specified review time.
"""
import json
import sys
from ipaddress import IPv4Network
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'plan', 'entry_limit')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'Database CIDR allow list IPv4-only case' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    names = ('networks',)
    if not all(type(record) is dict and set(record) == set(names) for record in (observed, expected)):
        return "UNKNOWN"
    for value in (observed['networks'], expected['networks']):
        if not (isinstance(value, list) and 0 < len(value) <= 256 and all(type(v) is str and str(IPv4Network(v)) == v for v in value) and len(value) == len(set(value))):
            return "UNKNOWN"
    observed['networks'] = set(observed['networks'])
    expected['networks'] = set(expected['networks'])
    plan, limit = approval["plan"], approval["entry_limit"]
    if plan not in ("Essentials", "Pro") or capture["plan"] != plan:
        return "UNKNOWN"
    if type(limit) is not int or type(capture["entry_limit"]) is not int or capture["entry_limit"] != limit:
        return "UNKNOWN"
    if not 4 <= limit <= 32 or (plan == "Pro" and limit != 32):
        return "UNKNOWN"
    if max(len(expected["networks"]), len(observed["networks"])) > limit:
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
# HTH Guide Excerpt: end monitor-redis-cloud-1-2-database-networks

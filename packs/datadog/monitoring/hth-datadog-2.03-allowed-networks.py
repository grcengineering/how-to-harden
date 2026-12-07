#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: datadog-2.3
#   guide: https://howtoharden.com/guides/datadog/#datadog/tm-2-3/monitor-datadog-2-3-allowed-networks
#   profile: L3
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://docs.datadoghq.com/api/latest/ip-allowlist/get-ip-allowlist.md
# HTH Guide Excerpt: begin monitor-datadog-2-3-allowed-networks
"""Review allowed networks for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-datadog.json, entry monitor-datadog-2-3-allowed-networks.
The reviewer binds tenant, subject, canonical source and review time. Use only
the vendor fields in the fixture. Drop content, raw headers and credential values.
A verdict covers this observation at the specified review time.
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
    tenant, subject = approval["tenant"], approval["subject"]
    if not all(isinstance(v, str) and v.strip() == v and v for v in (tenant, subject)):
        return "UNKNOWN"
    if capture["tenant"] != tenant or capture["subject"] != subject:
        return "UNKNOWN"
    if type(capture["http_status"]) is not int or capture["http_status"] != 200:
        return "UNKNOWN"
    if capture["source_url"] != 'https://api.datadoghq.com/api/v2/ip_allowlist':
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    response = capture["response"]
    from ipaddress import ip_network
    attrs = response["data"]["attributes"]
    if response["data"]["type"] != "ip_allowlist":
        return "UNKNOWN"
    entries = attrs["entries"]
    if type(entries) is not list or any(e["data"]["type"] != "ip_allowlist_entry" for e in entries):
        return "UNKNOWN"
    def networks(items):
        if type(items) is not list or not items or any(type(i) is not str for i in items):
            raise ValueError("incomplete networks")
        values = {ip_network(i, strict=True) for i in items}
        if len(values) != len(items):
            raise ValueError("duplicate network")
        return values
    expected = approval["expected"]
    if type(attrs["enabled"]) is not bool or type(expected["enabled"]) is not bool:
        return "UNKNOWN"
    actual = networks([e["data"]["attributes"]["cidr_block"] for e in entries])
    wanted = networks(expected["networks"])
    return "PASS" if actual == wanted and attrs["enabled"] == expected["enabled"] else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-datadog-2-3-allowed-networks

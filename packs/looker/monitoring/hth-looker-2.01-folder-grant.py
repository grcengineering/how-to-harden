#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: looker-2.1
#   guide: https://howtoharden.com/guides/looker/#looker/tm-2-1/monitor-looker-2-1-folder-grant
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-05): https://docs.cloud.google.com/looker/docs/reference/looker-api/latest/methods/Content/all_content_metadata_accesses
# HTH Guide Excerpt: begin monitor-looker-2-1-folder-grant
"""Review folder grant for one independently approved scope.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-looker.json, entry monitor-looker-2-1-folder-grant.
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
    if capture["artifact"] != 'Looker API 4.0 content metadata access entry' or approval["artifact"] != capture["artifact"]:
        return "UNKNOWN"
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    window = approval["max_age_seconds"]
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    required = ('instance', 'folder')
    scoped = approval["scope"]
    if type(scoped) is not dict or set(scoped) != set(required):
        return "UNKNOWN"
    if any(type(v) is not str or not v.strip() for v in scoped.values()):
        return "UNKNOWN"
    if capture["scope"] != scoped:
        return "UNKNOWN"
    response = capture["response"]
    expected = approval["expected"]
    rows = response["rows"]
    if type(rows) is not list:
        return "UNKNOWN"
    matches = [
        row for row in rows
        if (
            isinstance(row["id"], str)
            and row["id"] == subject
            and isinstance(row["content_metadata_id"], str)
            and row["content_metadata_id"] == expected["scope_1"]
        )
    ]
    if len(matches) != 1:
        return "UNKNOWN"
    record = matches[0]
    observed, approved = record["permission_type"], expected["value"]
    if any(type(value) is not str or not value.strip() for value in (observed, approved)):
        return "UNKNOWN"
    return "PASS" if observed == approved else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-looker-2-1-folder-grant

#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: amazon-ecr-2.1
#   guide: https://howtoharden.com/guides/amazon-ecr/#21-enable-scanning-for-all-in-scope-release-repositories
#   model: https://howtoharden.com/guides/amazon-ecr/#amazon-ecr/tm-2-1/monitor-amazon-ecr-2-1-effective-scan-mode
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent scope baseline, minimized AWS evidence
# Source (reviewed 2026-12-07): https://docs.aws.amazon.com/cli/latest/reference/ecr/batch-get-repository-scanning-configuration.html
# HTH Guide Excerpt: begin monitor-amazon-ecr-2-1-effective-scan-mode
"""Compare a scoped AWS observation. Supply independent approval JSON as the
only argument and the redacted observation on stdin. No collection or AWS call.
Aliases identify account (tenant), Region (parent) and repository (subject).
A custodian verifies source and completeness before projection. See the tests.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed', 'http_status')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'ECR GetRegistryScanningConfiguration plus BatchGetRepositoryScanningConfiguration scoped scan mode and frequency' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    observed, expected = capture["observed"], approval["expected"]
    if (type(capture["http_status"]) is not int or capture["http_status"] != 200
            or type(observed) is not dict or type(expected) is not dict):
        return "UNKNOWN"
    if set(observed) != {"mode", "frequency", "scan_on_push"} or set(expected) != {"minimum"}:
        return "UNKNOWN"
    if expected["minimum"] not in ("SCAN_ON_PUSH", "CONTINUOUS_SCAN"):
        return "UNKNOWN"
    mode, freq, on_push = observed["mode"], observed["frequency"], observed["scan_on_push"]
    if mode not in ("BASIC","ENHANCED") or freq not in ("MANUAL","SCAN_ON_PUSH","CONTINUOUS_SCAN") or type(on_push) is not bool:
        return "UNKNOWN"
    if (mode == "BASIC" and freq == "CONTINUOUS_SCAN") or (freq == "SCAN_ON_PUSH" and not on_push) or (freq == "MANUAL" and on_push):
        return "UNKNOWN"
    if mode == "ENHANCED" and freq == "CONTINUOUS_SCAN":
        return "PASS"
    return "PASS" if freq == "SCAN_ON_PUSH" and expected["minimum"] == "SCAN_ON_PUSH" else "FAIL"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-amazon-ecr-2-1-effective-scan-mode

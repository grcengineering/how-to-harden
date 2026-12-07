#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: couchbase-capella-1.3
#   guide: https://howtoharden.com/guides/couchbase-capella/#couchbase-capella/tm-1-3/monitor-couchbase-capella-1-3-audit-enabled
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, approved target and minimized local capture
# Source (reviewed 2026-12-05): https://docs.couchbase.com/cloud/security/audit-management.html
# HTH Guide Excerpt: begin monitor-couchbase-capella-1-3-audit-enabled
"""Arguments: approved Capella organization, project and cluster UUIDs.
Use a successful Enterprise Service Plan Operational cluster audit configuration read.
Preserve only auditEnabled and the exact source_url, omitting exempt-user names.
Event selection, user exemptions and receipt of audit records require separate review.

Supply JSON on stdin with source_url, response and current_for_review. Set the
last field to true only after confirming provenance, successful capture and
freshness for this review. Never include secrets, headers or raw personal data.
"""
import json
import re
import sys


def assess(capture, organization, project, cluster):
    uuid = r"[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}"
    if not all(re.fullmatch(uuid, value) for value in (organization, project, cluster)):
        return "UNKNOWN"
    expected = (f"https://cloudapi.cloud.couchbase.com/v4/organizations/{organization}"
                f"/projects/{project}/clusters/{cluster}/auditLog")
    if capture.get("source_url") != expected:
        return "UNKNOWN"
    enabled = capture["response"].get("auditEnabled")
    if type(enabled) is not bool:
        return "UNKNOWN"
    return "PASS" if enabled else "FAIL"


def unique_fields(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError("duplicate field")
    return record


try:
    capture = json.load(sys.stdin, object_pairs_hook=unique_fields)
    if capture.get("current_for_review") is True:
        verdict = assess(capture, *sys.argv[1:])
    else:
        verdict = "UNKNOWN"
except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-couchbase-capella-1-3-audit-enabled

#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: github-2.4
#   guide: https://howtoharden.com/guides/github/#github/tm-2-4/monitor-github-2-4-default-branch-signatures
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, independent review baseline and a minimized local capture
# Source (reviewed 2026-12-07): https://docs.github.com/en/rest/repos/rules#get-rules-for-a-branch
# HTH Guide Excerpt: begin monitor-github-2-4-default-branch-signatures
"""Compare resolved repository default branch, its metadata, explicit classic required-signatures response and all pages of effective branch rules with an independently approved baseline.

Read an independent approval JSON file (sole argument) and a minimized capture
on stdin. See tests/fixtures/threat-control-github.json, entry monitor-github-2-4-default-branch-signatures.
Use matching repository and default-branch records, classic signature protection and the branch-effective rules listing. A custodian records classic_enabled as null when unavailable. rules_complete requires the terminal page; a signed sample is inadmissible. The case, source,
owner, parent and subject aliases are local evidence metadata. No collection runs.
Resolved repository default branch, its metadata, explicit classic required-
signatures response and all pages of effective branch rules. The responsible
organization or repository administrator records the named scope and the
revision or review time; retain only redacted metadata.

Evidence limit: An inaccessible classic policy and no applicable ruleset
evidence is unknown. A protected flag, sign-off, evaluate-only ruleset or signed
sample cannot supply a verdict.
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
    if type(capture) is not dict or set(capture) != set(('tenant', 'parent', 'subject', 'case', 'custodian', 'source', 'captured_at', 'complete', 'observed')):
        return "UNKNOWN"
    for key in scope:
        value = approval[key]
        if type(value) is not str or not value.strip() or capture[key] != value:
            return "UNKNOWN"
    if capture["complete"] is not True or capture["source"] != 'Resolved repository default branch, its metadata, explicit classic required-signatures response and all pages of effective branch rules' or approval["source"] != capture["source"]:
        return "UNKNOWN"
    window = approval["max_age_seconds"]
    age = (instant(approval["review_at"]) - instant(capture["captured_at"])).total_seconds()
    if type(window) is not int or not 0 < window <= 604800 or not 0 <= age <= window:
        return "UNKNOWN"
    if approval["expected"] != {"signature_requirement": True} or approval["expected"]["signature_requirement"] is not True:
        return "UNKNOWN"
    record = capture["observed"]
    fields = {"default_branch", "branch_name", "protected", "classic_enabled", "classic_source",
              "effective_source", "rules_complete", "signature_rule_present"}
    if type(record) is not dict or set(record) != fields:
        return "UNKNOWN"
    if record["default_branch"] != approval["subject"] or record["branch_name"] != approval["subject"]:
        return "UNKNOWN"
    if type(record["protected"]) is not bool:
        return "UNKNOWN"
    classic = record["classic_enabled"]
    if type(classic) is not bool or record["classic_source"] != "required-signatures-for-branch":
        classic = None
    if classic is True:
        return "PASS"
    # The branch-effective endpoint excludes disabled and evaluate-only rules.
    # A custodian must resolve the same branch and verify the terminal page.
    if record["effective_source"] != "active-rules-for-branch" or record["rules_complete"] is not True:
        return "UNKNOWN"
    rule = record["signature_rule_present"]
    if rule is True:
        return "PASS"
    if rule is False and classic is False:
        return "FAIL"
    return "UNKNOWN"



try:
    if len(sys.argv) != 2:
        raise ValueError("expected independent review baseline")
    with open(sys.argv[1], encoding="utf-8") as stream:
        verdict = assess(read_json(stream), read_json(sys.stdin))
except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-github-2-4-default-branch-signatures

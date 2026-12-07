#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: fastly-1.1
#   guide: https://howtoharden.com/guides/fastly/#fastly/tm-1-1/monitor-fastly-1-1-customer-2fa
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, approved target and minimized local capture
# Source (reviewed 2026-12-05): https://www.fastly.com/documentation/reference/api/account/customer/
# HTH Guide Excerpt: begin monitor-fastly-1-1-customer-2fa
"""Argument: independently approved Fastly customer ID. Keep id and force_2fa from
an existing successful Get customer details response whose customer requires 2FA.
Organization policy and an individual's factor use need separate review.

Supply JSON on stdin with source_url, response and current_for_review. Set the
last field to true only after confirming provenance, successful capture and
freshness for this review. Never include secrets, headers or raw personal data.
"""
import json
import re
import sys


def assess(capture, customer):
    if not re.fullmatch(r"[A-Za-z0-9]+", customer):
        return "UNKNOWN"
    if capture.get("source_url") != f"https://api.fastly.com/customer/{customer}":
        return "UNKNOWN"
    response = capture["response"]
    enabled = response.get("force_2fa")
    if response.get("id") != customer or type(enabled) is not bool:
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
# HTH Guide Excerpt: end monitor-fastly-1-1-customer-2fa

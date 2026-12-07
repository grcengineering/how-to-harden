#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: cloudflare-1.6
#   guide: https://howtoharden.com/guides/cloudflare/#cloudflare/tm-1-6/monitor-cloudflare-1-6-member-2fa
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, approved target and minimized local capture
# Source (reviewed 2026-12-05): https://developers.cloudflare.com/api/resources/accounts/methods/get/
# HTH Guide Excerpt: begin monitor-cloudflare-1-6-member-2fa
"""Argument: independently approved account ID. Use a minimized Account Details response
from an authorized read of that account. Keep success, result.id and
result.settings.enforce_twofactor. This flag describes membership requirements.

Supply JSON on stdin with source_url, response and current_for_review. Set the
last field to true only after confirming provenance, successful capture and
freshness for this review. Never include secrets, headers or raw personal data.
"""
import json
import re
import sys


def assess(capture, account):
    if not re.fullmatch(r"[a-f0-9]{32}", account):
        return "UNKNOWN"
    if capture.get("source_url") != f"https://api.cloudflare.com/client/v4/accounts/{account}":
        return "UNKNOWN"
    response = capture["response"]
    if response.get("success") is not True or response["result"].get("id") != account:
        return "UNKNOWN"
    enabled = response["result"]["settings"].get("enforce_twofactor")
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
# HTH Guide Excerpt: end monitor-cloudflare-1-6-member-2fa

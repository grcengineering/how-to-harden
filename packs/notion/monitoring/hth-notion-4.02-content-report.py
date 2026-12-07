#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: notion-4.2
#   guide: https://howtoharden.com/guides/notion/#notion/tm-4-2/monitor-notion-4-2-content-report
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, independent approval and a minimized local capture
# Source (reviewed 2026-12-05): https://developers.notion.com/reference/admin/get-content-pages-analytics-report
# HTH Guide Excerpt: begin monitor-notion-4-2-content-report
"""Check the status of one previously requested, redacted content-pages report.
Record API version as notion_version, independently of the report body. Never
retain a download link, error text, page rows or viewer history.

Pass the independent approval JSON file as the sole argument. Supply the capture
on stdin with tenant, source_url, http_status, current_for_review and response.
Use opaque IDs for scope. The capture owner confirms provenance, scope and time
before setting current_for_review to true. For source_url retain the canonical
resource URL and the scope parameters shown in the synthetic fixture. Drop
pagination and field selection after confirming what the capture covers.
Example inputs: tests/fixtures/threat-control-notion.json under
monitor-notion-4-2-content-report.
Omit credentials, headers, names and content. Output covers this observation only.
"""
import json
import re
import sys


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result


def assess(approval, capture):
    tenant = approval["tenant"]
    subject = approval["subject"]
    if not all(isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_.:#@+-]{1,180}", v) for v in (tenant, subject)):
        return "UNKNOWN"
    if capture.get("current_for_review") is not True or capture.get("tenant") != tenant:
        return "UNKNOWN"
    if type(capture.get("http_status")) is not int or capture["http_status"] != 200:
        return "UNKNOWN"
    if capture.get("source_url") != f"https://api.notion.com/admin/v1/analytics/content_pages/reports/{subject}?workspace_id={tenant}":
        return "UNKNOWN"
    response = capture["response"]
    if capture["notion_version"] != "2026-06-01" or "download_url" in response:
        return "UNKNOWN"
    if response["object"] != "analytics_report" or response["report_type"] != "content_pages":
        return "UNKNOWN"
    if response["id"] != subject or response["workspace_id"] != tenant:
        return "UNKNOWN"
    if response["start_date"] != approval["start"] or response["end_date"] != approval["end"]:
        return "UNKNOWN"
    if response["time_zone"] != approval["zone"]:
        return "UNKNOWN"
    status = response["status"]
    if status == "failed":
        return "FAIL"
    if status != "completed" or type(response.get("row_count")) is not int or response["row_count"] < 1:
        return "UNKNOWN"
    return "PASS"


try:
    if len(sys.argv) != 2:
        raise ValueError("expected an approval file")
    with open(sys.argv[1], encoding="utf-8") as source:
        approval = json.load(source, object_pairs_hook=unique_fields)
    capture = json.load(sys.stdin, object_pairs_hook=unique_fields)
    verdict = assess(approval, capture)
except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-notion-4-2-content-report

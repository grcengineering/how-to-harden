#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: salesforce-5.1
#   guide: https://howtoharden.com/guides/salesforce/#salesforce/tm-5-1/monitor-salesforce-5-1-api-file
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, scoped offline JSON capture
# Source (reviewed 2026-12-05): https://developer.salesforce.com/docs/platform/object-reference/references/standard-objects/object-eventlogfile.html
# HTH Guide Excerpt: begin monitor-salesforce-5-1-api-file
"""Arguments: expected org ID and closed UTC day (YYYY-MM-DD).
Wrap the captured query result in a local JSON record with org_id, day, result and
boolean attestations: licensed_activity_expected (for EventType API), query_covers_day,
within_retention and delivery_window_closed. The capture owner must establish each one.
Select EventType, Interval and LogDate. File presence does not measure SIEM delivery.
"""
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone


def assess(capture, org, expected):
    if not re.fullmatch(r"00D[A-Za-z0-9]{12}(?:[A-Za-z0-9]{3})?", org) or capture.get("org_id") != org:
        return "UNKNOWN"
    if expected >= datetime.now(timezone.utc).date() or capture.get("day") != expected.isoformat():
        return "UNKNOWN"
    prerequisites = ("licensed_activity_expected", "query_covers_day", "within_retention", "delivery_window_closed")
    if not all(capture.get(key) is True for key in prerequisites):
        return "UNKNOWN"
    result = capture["result"]
    rows = result.get("records")
    if result.get("done") is not True or not isinstance(rows, list):
        return "UNKNOWN"
    if type(result.get("totalSize")) is not int or result["totalSize"] != len(rows):
        return "UNKNOWN"
    found = False
    for row in rows:
        if row.get("attributes", {}).get("type") != "EventLogFile":
            return "UNKNOWN"
        if not isinstance(row.get("EventType"), str) or row.get("Interval") not in {"Daily", "Hourly"}:
            return "UNKNOWN"
        timestamp = datetime.fromisoformat(row["LogDate"].replace("Z", "+00:00"))
        if timestamp.utcoffset() != timedelta(0):
            return "UNKNOWN"
        if row["EventType"] == "API" and row["Interval"] == "Daily" and timestamp.date() == expected:
            found = True
    return "PASS" if found else "FAIL"


try:
    verdict = assess(json.load(sys.stdin), sys.argv[1], date.fromisoformat(sys.argv[2]))
except (ValueError, TypeError, IndexError, AttributeError, KeyError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-salesforce-5-1-api-file

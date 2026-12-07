#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: claude-tag-1.2
#   guide: https://howtoharden.com/guides/claude-tag/#claude-tag/tm-1-2/monitor-claude-tag-1-2-channel-stop
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, scoped offline JSON capture
# Source (reviewed 2026-12-05): https://platform.claude.com/docs/en/manage-claude/claude-tag-api
# HTH Guide Excerpt: begin monitor-claude-tag-1-2-channel-stop
"""Pass an expected channel API ID and pipe its include_inherited=true result on stdin."""
import json
import re
import sys


def assess(row, channel):
    if not re.fullmatch(r"slch_[A-Za-z0-9]+", channel) or row.get("id") != channel:
        return "UNKNOWN"
    if row.get("type") != "slack_channel" or not isinstance(row.get("sources"), dict):
        return "UNKNOWN"
    origin = row["sources"].get("enabled")
    if not isinstance(origin, dict):
        return "UNKNOWN"
    source = origin.get("type")
    if source == "slack_channel":
        if origin.get("slack_channel_id") != channel:
            return "UNKNOWN"
    elif source == "slack_workspace":
        if not re.fullmatch(r"slws_[A-Za-z0-9]+", origin.get("slack_workspace_id", "")):
            return "UNKNOWN"
    elif source == "slack_grid_channel":
        if not all(isinstance(origin.get("slack", {}).get(k), str) and origin["slack"][k]
                   for k in ("workspace_id", "channel_id")) or row.get("settings", {}).get("enabled") is not True:
            return "UNKNOWN"
    elif source not in {"default", "slack_default"}:
        return "UNKNOWN"
    enabled = row.get("settings", {}).get("enabled")
    if type(enabled) is not bool:
        return "UNKNOWN"
    return "FAIL" if enabled else "PASS"


try:
    verdict = assess(json.load(sys.stdin), sys.argv[1])
except (ValueError, TypeError, IndexError, AttributeError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-claude-tag-1-2-channel-stop

#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: trello-2.1
#   guide: https://howtoharden.com/guides/trello/#trello/tm-2-1/monitor-trello-2-1-board-visibility
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, minimized local JSON capture and independent approval
# Source (reviewed 2026-12-05): https://developer.atlassian.com/cloud/trello/rest/api-group-boards/
# HTH Guide Excerpt: begin monitor-trello-2-1-board-visibility
"""Arguments: approved sensitive board ID and expected Workspace ID.
Supply board with id, idOrganization and prefs.permissionLevel from an existing
authorized board read. The result covers only the board visibility preference.
Set current_for_review to true only after verifying provenance and capture time
against the current review window. Omit credentials, headers and personal content.
"""
import json
import re
import sys


def assess(capture, board_id, workspace):
    if not all(re.fullmatch(r"[a-f0-9]{24}", value) for value in (board_id, workspace)):
        return "UNKNOWN"
    board = capture["board"]
    if board.get("id") != board_id or board.get("idOrganization") != workspace:
        return "UNKNOWN"
    visibility = board.get("prefs", {}).get("permissionLevel")
    if visibility == "private":
        return "PASS"
    return "FAIL" if visibility in {"org", "public", "enterprise", "domain"} else "UNKNOWN"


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
# HTH Guide Excerpt: end monitor-trello-2-1-board-visibility

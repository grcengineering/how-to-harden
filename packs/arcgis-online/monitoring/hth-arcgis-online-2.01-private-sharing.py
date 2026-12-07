#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: arcgis-online-2.1
#   guide: https://howtoharden.com/guides/arcgis-online/#arcgis-online/tm-2-1/monitor-arcgis-online-2-1-private-sharing
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, scoped offline JSON capture
# Source (reviewed 2026-12-05): https://developers.arcgis.com/rest/users-groups-and-items/portal-self/
# HTH Guide Excerpt: begin monitor-arcgis-online-2-1-private-sharing
"""Pass the expected internal organization ID and a current signed-in Portal Self capture.
This profile requires an internal, non-Verified ArcGIS Online organization. Item sharing
and privileged publishers require independent review. No item or user values are emitted.
"""
import json
import sys


def assess(portal, org):
    if not org.strip() or portal.get("id") != org or portal.get("user", {}).get("orgId") != org:
        return "UNKNOWN"
    if portal.get("isVerified") is not False or portal.get("isPortal") is not False:
        return "UNKNOWN"
    access, sharing = portal.get("access"), portal.get("canSharePublic")
    if access not in {"private", "public"} or type(sharing) is not bool:
        return "UNKNOWN"
    return "PASS" if access == "private" and not sharing else "FAIL"


try:
    verdict = assess(json.load(sys.stdin), sys.argv[1])
except (ValueError, IndexError, TypeError, AttributeError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-arcgis-online-2-1-private-sharing

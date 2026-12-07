#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: aws-1.1
#   guide: https://howtoharden.com/guides/aws/#aws/tm-1-1/monitor-aws-1-1-feature-set
#   profile: L1
#   mode: read-only
#   requires: Python 3.11+, scoped offline JSON capture
# Source (reviewed 2026-12-05): https://docs.aws.amazon.com/organizations/latest/APIReference/API_Organization.html
# HTH Guide Excerpt: begin monitor-aws-1-1-feature-set
"""Pass the expected organization ID and a current DescribeOrganization capture on stdin.
Checks the all-features prerequisite only. Review SCP enablement, attachments and ancestry separately.
"""
import json
import re
import sys


def assess(capture, expected):
    org = capture.get("Organization")
    if not re.fullmatch(r"o-[a-z0-9]{10,32}", expected) or not isinstance(org, dict) or org.get("Id") != expected:
        return "UNKNOWN"
    return {"ALL": "PASS", "CONSOLIDATED_BILLING": "FAIL"}.get(org.get("FeatureSet"), "UNKNOWN")


try:
    verdict = assess(json.load(sys.stdin), sys.argv[1])
except (ValueError, IndexError, TypeError, AttributeError):
    verdict = "UNKNOWN"
print(verdict)
sys.exit({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict])
# HTH Guide Excerpt: end monitor-aws-1-1-feature-set

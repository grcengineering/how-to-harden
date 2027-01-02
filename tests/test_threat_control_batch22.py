# hth-covers: packs/atlassian/monitoring packs/contentful/monitoring packs/gitlab/monitoring packs/jira-cloud/monitoring
# hth-covers: packs/launchdarkly/monitoring packs/postman/monitoring packs/replit/monitoring packs/snyk/monitoring
"""Verify each published batch 22 observation against minimized local fixtures."""
import json
import subprocess
import sys

import test_threat_control_batch19 as fixture_contract


class DevelopmentPlatformObservations(fixture_contract.SecurityPlatformObservations):
    guides = (
        "gitlab", "jira-cloud", "atlassian", "launchdarkly",
        "postman", "snyk", "replit", "contentful",
    )

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        capture = fixture["capture"]
        baseline = fixture["approval"]
        for field in ("permission_mode", "token_mode", "reference_kind",
                      "currency", "limit_mode", "period"):
            if field not in capture:
                continue
            with self.subTest(unsupported_context=field):
                # Agreement between two unsupported modes cannot earn a PASS.
                baseline_path.write_text(json.dumps({**baseline, field: "other"}))
                result = subprocess.run(
                    [sys.executable, str(path), str(baseline_path)],
                    input=json.dumps({**capture, field: "other"}),
                    capture_output=True, text=True, timeout=5,
                )
                self.assertEqual((result.returncode, result.stdout, result.stderr),
                                 (2, "UNKNOWN\n", ""))

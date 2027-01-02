# hth-covers: packs/anthropic-api/monitoring packs/anthropic-claude/monitoring packs/chatgpt-dots/monitoring packs/chatgpt-enterprise/monitoring
# hth-covers: packs/chatgpt-work-codex/monitoring packs/claude-code/monitoring packs/claude-enterprise/monitoring packs/openai-api/monitoring
"""Verify the batch 27 projections against independent synthetic baselines."""
import json
import subprocess
import sys

import test_threat_control_batch19 as fixture_contract


class ProductScopedObservations(fixture_contract.SecurityPlatformObservations):
    guides = ("anthropic-api", "anthropic-claude", "claude-enterprise", "claude-code",
              "chatgpt-dots", "chatgpt-enterprise", "chatgpt-work-codex", "openai-api")

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        capture = fixture["capture"]
        invalid = []
        if "terminal_page" in capture:
            invalid.append({**capture, "terminal_page": False})
        if "matching_rows" in capture:
            invalid.extend({**capture, "matching_rows": count} for count in (0, 2, True))
        if "session-duration" in path.stem:
            invalid.append({**capture, "organization_kind": "Console"})
            invalid.append({**capture, "observed": {"seconds": 259200}})
        if "inference-regions" in path.stem:
            invalid.append({**capture, "observed": {"regions": "unspecified"}})
        if "session-review" in path.stem or "approval-reviewers" in path.stem:
            invalid.append({**capture, "observed": {"mode": "unsupported"}})
        baseline_path.write_text(json.dumps(fixture["approval"]))
        for record in invalid:
            result = subprocess.run([sys.executable, str(path), str(baseline_path)],
                                    input=json.dumps(record), capture_output=True,
                                    text=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (2, "UNKNOWN\n", ""))

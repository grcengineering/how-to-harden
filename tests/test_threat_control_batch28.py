# hth-covers: packs/cursor-cloud-agents/monitoring packs/cursor-origin/monitoring packs/cursor/monitoring packs/devin-cli/monitoring
# hth-covers: packs/devin-desktop/monitoring packs/devin-federal/monitoring packs/devin/monitoring packs/factory/monitoring
"""Exercise organization, client and deployment boundaries with redacted fixtures."""
import json
import subprocess
import sys

import test_threat_control_batch19 as fixture_contract


class AgentPlatformObservations(fixture_contract.SecurityPlatformObservations):
    guides = ("cursor", "cursor-origin", "cursor-cloud-agents", "devin",
              "devin-desktop", "devin-cli", "devin-federal", "factory")

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        capture = fixture["capture"]
        observed = capture["observed"]
        baseline = fixture["approval"]
        cases = []
        if "terminal_page" in capture:
            cases.append((baseline, {**capture, "terminal_page": False}, "UNKNOWN"))
        for field in observed:
            if field.endswith("_alias"):
                for invalid in ([], ["subjectA", "subjectB"]):
                    cases.append((baseline, {**capture, "observed": {**observed, field: invalid}}, "UNKNOWN"))
        if "enabled_entries" in observed:
            empty = {**observed, "enabled_entries": []}
            cases.append((baseline, {**capture, "observed": empty}, "FAIL"))
            cases.append(({**baseline, "expected": empty}, {**capture, "observed": empty}, "UNKNOWN"))
        if "retention_days" in observed and "factory" in path.name:
            for invalid in (13, 366):
                cases.append((baseline, {**capture, "observed": {**observed, "retention_days": invalid}}, "UNKNOWN"))
        if "run_status" in observed:
            cases.append((baseline, {**capture, "observed": {"run_status": "UNRECOGNIZED"}}, "UNKNOWN"))
        for approved, record, verdict in cases:
            baseline_path.write_text(json.dumps(approved))
            result = subprocess.run([sys.executable, str(path), str(baseline_path)],
                                    input=json.dumps(record), capture_output=True, text=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (fixture_contract.EXIT[verdict], verdict + "\n", ""))

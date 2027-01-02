# hth-covers: packs/uipath-automation-cloud/monitoring packs/vanta/monitoring packs/vercel/monitoring packs/windows-11/monitoring
# hth-covers: packs/workato/monitoring packs/youtrack-cloud/monitoring packs/ziphq/monitoring packs/zoho-one/monitoring
"""Check batch 38 evidence scope and reciprocal monitoring entries offline."""
import json
import subprocess
import sys

import test_threat_control_batch19 as contract


class Batch38Observations(contract.SecurityPlatformObservations):
    guides = ("uipath-automation-cloud", "vanta", "vercel", "windows-11",
              "workato", "youtrack-cloud", "ziphq", "zoho-one")

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        record = fixture["capture"]
        baseline_path.write_text(json.dumps(fixture["approval"]))
        common = {"tenant", "parent", "subject", "case", "custodian", "source",
                  "complete", "captured_at", "observed", "window_start", "window_end"}
        invalid = [(key, {key: None}) for key in record.keys() - common]
        if "delivery_mode" in record["observed"]:
            invalid.append(("unrecognized download mode", {"observed": {"delivery_mode": 17}}))
        for prerequisite, changes in invalid:
            with self.subTest(prerequisite=prerequisite):
                result = subprocess.run(
                    [sys.executable, str(path), str(baseline_path)],
                    input=json.dumps({**record, **changes}),
                    capture_output=True, text=True, timeout=5,
                )
                self.assertEqual((result.returncode, result.stdout, result.stderr),
                                 (contract.EXIT["UNKNOWN"], "UNKNOWN\n", ""))

# hth-covers: packs/n8n/monitoring packs/nintex-ce-platform/monitoring packs/niteshift/monitoring packs/notta/monitoring
# hth-covers: packs/ona/monitoring packs/poke/monitoring packs/qualtrics-xm/monitoring packs/shopify/monitoring
"""Exercise each batch 37 observation against an independent local baseline."""
import json
import subprocess
import sys

import test_threat_control_batch19 as contract


class Batch37Observations(contract.SecurityPlatformObservations):
    guides = ("n8n", "nintex-ce-platform", "niteshift", "notta",
              "ona", "poke", "qualtrics-xm", "shopify")

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        record = fixture["capture"]
        baseline_path.write_text(json.dumps(fixture["approval"]))
        common = {"tenant", "parent", "subject", "case", "custodian", "source",
                  "complete", "captured_at", "observed", "window_start", "window_end"}
        for prerequisite in record.keys() - common:
            with self.subTest(prerequisite=prerequisite):
                result = subprocess.run(
                    [sys.executable, str(path), str(baseline_path)],
                    input=json.dumps({**record, prerequisite: None}),
                    text=True, capture_output=True, timeout=5,
                )
                self.assertEqual((result.returncode, result.stdout, result.stderr),
                                 (contract.EXIT["UNKNOWN"], "UNKNOWN\n", ""))

        # A date is meaningful for Ona's displayed expiry. Qualtrics needs
        # an instant with an offset to compare accountExpirationDate.
        for field, invalid in (("expiration_date", "2026-02-30"),
                               ("account_expiration", "2026-12-12T00:00:00")):
            if field in record["observed"]:
                observation = {**record["observed"], field: invalid}
                result = subprocess.run(
                    [sys.executable, str(path), str(baseline_path)],
                    input=json.dumps({**record, "observed": observation}),
                    text=True, capture_output=True, timeout=5,
                )
                self.assertEqual((result.returncode, result.stdout, result.stderr),
                                 (contract.EXIT["UNKNOWN"], "UNKNOWN\n", ""))

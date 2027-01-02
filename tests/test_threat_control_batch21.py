# hth-covers: packs/cisco-meraki/monitoring packs/cisco-secure-access/monitoring packs/cyera/monitoring packs/microsoft-azure/monitoring
# hth-covers: packs/orca/monitoring packs/tenable/monitoring packs/wiz/monitoring packs/zscaler/monitoring
"""Exercise scoped network and cloud policy observations with local fixtures."""
import json
import subprocess
import sys

import test_threat_control_batch19 as fixture_contract


class NetworkCloudObservations(fixture_contract.SecurityPlatformObservations):
    guides = (
        "cisco-meraki", "cisco-secure-access", "cyera", "microsoft-azure",
        "orca", "tenable", "wiz", "zscaler",
    )

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        if "inspection_group" not in fixture["capture"]["observed"]:
            return
        # A matching baseline and capture still cannot turn two IDs into the
        # single group reference documented on an Internet access profile.
        for aliases in ([], ["inspectionA", "inspectionB"]):
            with self.subTest(aliases=aliases):
                fields = {"inspection_group": aliases}
                approval = {**fixture["approval"], "expected": fields}
                capture = {**fixture["capture"], "observed": fields}
                baseline_path.write_text(json.dumps(approval))
                result = subprocess.run(
                    [sys.executable, str(path), str(baseline_path)],
                    input=json.dumps(capture), capture_output=True, text=True, timeout=5,
                )
                self.assertEqual((result.returncode, result.stdout, result.stderr),
                                 (2, "UNKNOWN\n", ""))

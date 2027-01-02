# hth-covers: packs/aws-iam-identity-center/monitoring packs/island/monitoring packs/keeper/monitoring packs/lastpass/monitoring
# hth-covers: packs/microsoft-entra-id/monitoring packs/okta/monitoring packs/sailpoint/monitoring packs/tailscale/monitoring
"""Check identity and access observations against the shared offline fixture contract."""
import json
import subprocess
import sys

import test_threat_control_batch19 as fixture_contract


class IdentityAccessObservations(fixture_contract.SecurityPlatformObservations):
    guides = (
        "aws-iam-identity-center", "microsoft-entra-id", "okta", "sailpoint",
        "keeper", "lastpass", "island", "tailscale",
    )

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        capture = fixture["capture"]
        baseline_path.write_text(json.dumps(fixture["approval"]))
        transitional = {
            "EncryptionStatus": ("UPDATING", "UPDATE_FAILED"),
            "Status": ("CREATION_IN_PROGRESS", "CREATION_FAILED"),
            "trusted_countries_mode": ("Block List",),
            "profile_blocks_untrusted_geographies": (False, 1),
        }
        for field, states in transitional.items():
            if field in capture:
                for state in (*states, None):
                    with self.subTest(field=field, state=state):
                        result = subprocess.run(
                            [sys.executable, str(path), str(baseline_path)],
                            input=json.dumps({**capture, field: state}),
                            capture_output=True, text=True, timeout=5,
                        )
                        self.assertEqual((result.returncode, result.stdout, result.stderr),
                                         (2, "UNKNOWN\n", ""))

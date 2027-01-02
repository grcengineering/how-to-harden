# hth-covers: packs/alertmedia/monitoring packs/articulate-360/monitoring packs/envoy/monitoring packs/genesys-cloud-cx/monitoring
# hth-covers: packs/kustomer/monitoring packs/servicenow/monitoring packs/textexpander/monitoring packs/ukg/monitoring
"""Cross-check batch 26's offline observations, scopes and generated excerpts."""
import json
import subprocess
import sys

import test_threat_control_batch19 as fixture_contract


class AdministrativeObservations(fixture_contract.SecurityPlatformObservations):
    guides = ("envoy", "ukg", "servicenow", "alertmedia", "articulate-360",
              "kustomer", "genesys-cloud-cx", "textexpander")

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        approval, capture = fixture["approval"], fixture["capture"]

        def expect_unknown(expected, observed):
            baseline_path.write_text(json.dumps(expected))
            result = subprocess.run([sys.executable, str(path), str(baseline_path)],
                                    input=json.dumps(observed), text=True,
                                    capture_output=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (2, "UNKNOWN\n", ""))

        for field in ("retention_mode", "assignment_kind", "inventory_filter", "binding_kind",
                      "organization_kind", "preference_domain", "grant_kind", "environment",
                      "guardrail", "identity_provider"):
            if field in capture:
                expect_unknown({**approval, field: "unsupported"}, {**capture, field: "unsupported"})
        if "terminal_page" in capture:
            expect_unknown(approval, {**capture, "terminal_page": False})
        for field in ("members", "role_alias", "profile_alias"):
            if field in approval["expected"]:
                expect_unknown({**approval, "expected": {**approval["expected"], field: []}},
                               {**capture, "observed": {**capture["observed"], field: []}})
